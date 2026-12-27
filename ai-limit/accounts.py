"""Which Claude account is active, and which local source has its quota.

The desktop app keeps its own login; ~/.claude/.credentials.json only follows the
terminal CLI. The app records the active organisation in config.json and per-account
usage samples in plan-usage-history.json. Tokens are never read from the app.
"""
from __future__ import annotations
import json
import os
import re
from pathlib import Path
import time

HOME = Path(os.environ.get('USERPROFILE', str(Path.home())))
APP_ROOT = Path(os.environ.get('LOCALAPPDATA', str(HOME/'AppData'/'Local')))/'Claude-Data'
HISTORY_FRESH = 1200  # The app samples roughly every 15 minutes.
_memo = {}


def stamp(path):
    try:
        info=path.stat()
        return info.st_mtime_ns,info.st_size
    except OSError:
        return None


def read(path):
    """Parsed JSON object, re-read only on change. A half-written file keeps the last good copy."""
    version=stamp(path)
    known=_memo.get(path)
    if known and known[0]==version:
        return known[1]
    if version is None:
        return {}
    try:
        data=json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data,dict):
            raise ValueError
    except (OSError,ValueError):
        return known[1] if known else {}
    _memo[path]=(version,data)
    return data


def app_file(name):
    found=[p for p in APP_ROOT.glob('claude_*/'+name) if stamp(p)]
    return max(found,key=lambda p:stamp(p)[0]) if found else None


def credential_files():
    """Default CLI login first, then optional per-account CLAUDE_CONFIG_DIR logins."""
    return [HOME/'.claude'/'.credentials.json']+sorted(HOME.glob('.claude-*/.credentials.json'))


def credential_org(path):
    oauth=read(path).get('claudeAiOauth')
    if not isinstance(oauth,dict):
        return None
    if oauth.get('organizationUuid'):
        return oauth['organizationUuid']
    # Older CLI logins keep the organisation only in the profile file.
    folder=path.parent
    profile=read((HOME if folder==HOME/'.claude' else folder)/'.claude.json').get('oauthAccount')
    return profile.get('organizationUuid') if isinstance(profile,dict) else None


def active_org():
    path=app_file('config.json')
    org=read(path).get('lastActiveOrgUuid') if path else None
    return org if isinstance(org,str) and org else credential_org(credential_files()[0])


def credentials_for(org):
    """Login file of this account, longest-lived token first; None if it has no CLI login."""
    paths=[p for p in credential_files() if stamp(p) and (org is None or credential_org(p)==org)]
    return max(paths,key=lambda p:(read(p).get('claudeAiOauth') or {}).get('expiresAt') or 0) if paths else None


def live_login(org,now=None):
    """True while a terminal login of this account can be queried directly."""
    now=time.time() if now is None else now
    path=credentials_for(org)
    oauth=(read(path).get('claudeAiOauth') or {}) if path else {}
    return bool(oauth.get('accessToken')) and (oauth.get('expiresAt') or 0)/1000>now


def login_folder(org):
    """Where this account signs in, without touching another account's login."""
    path=credentials_for(org)
    # The id comes from another program's file: never let it form a path.
    return path.parent if path else HOME/('.claude-'+re.sub('[^0-9A-Za-z]','',str(org))[:8])


def app_sample(org,now=None):
    """Latest (time, session %, weekly %) the app recorded for this account."""
    now=time.time() if now is None else now
    path=app_file('plan-usage-history.json')
    samples=read(path).get('samples') if path else None
    for item in reversed(samples if isinstance(samples,list) else []):
        try:
            if item['org']!=org:
                continue
            when=item['t']/1000
            values=float(item['u']['fh']),float(item['u']['sd'])
            if when<=now+60 and all(0<=v<=100 for v in values):
                return (min(when,now),)+values
        except (KeyError,TypeError,ValueError):
            continue
    return None


def version():
    """Changes when the account, any of its logins or the app's samples change."""
    history=app_file('plan-usage-history.json')
    return active_org(),tuple(stamp(p) for p in credential_files()),stamp(history) if history else None
