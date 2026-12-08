"""Put the Claude API key into the local .env file without it showing on screen, then check it works.

  python -m ladder.setkey            type (or paste) the key when asked; the typing is hidden; then it runs the ping
  python -m ladder.setkey --no-ping  save only
  python -m ladder.setkey --remove   take the key out of .env again

Where it goes
  The .env file in the repository root (created from .env.example when missing). .env is in .gitignore, so it is never
  committed. The file is made readable by your user only. This command never prints the key, only whether it is set.

Rules (CLAUDE.md section 5, docs/engine/CLAUDE_API.md)
  Never paste the key into chat, a commit, HANDOFF.md, a product file or a log. If a key was exposed, revoke it in the
  Anthropic Console and make a new one."""
import getpass, json, os, re, stat, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, '..', '..'))
NAME = 'ANTHROPIC_API_KEY'


def env_path(repo=REPO):
    return os.path.join(repo, '.env')


def check_key(key):
    """Plain-language problem with a typed key, or None when it looks usable. The key is never echoed back."""
    if not key: return 'nothing was typed'
    if re.search(r'\s', key): return 'the key contains a space or line break (copy it again without spaces)'
    if key.startswith(('"', "'")): return 'remove the quote marks around the key'
    if len(key) < 20: return 'the key is too short to be an API key (check you copied all of it)'
    return None


def is_ignored(path, repo=REPO):
    """True when git ignores the file (so it can never be committed by accident). None when git cannot tell."""
    try:
        r = subprocess.run(['git', '-C', repo, 'check-ignore', '-q', path], capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return {0: True, 1: False}.get(r.returncode)


def write_key(key, path, example=None):
    """Set (or with key=None remove) the ANTHROPIC_API_KEY line in .env, keeping every other line as it is."""
    src = path if os.path.exists(path) else example if example and os.path.exists(example) else None
    lines = []
    if src:
        with open(src, encoding='utf-8') as f: lines = f.read().splitlines()
    out, done = [], False
    for line in lines:
        if line.split('=', 1)[0].strip() == NAME and not line.lstrip().startswith('#'):
            if key is not None and not done: out.append(f'{NAME}={key}')
            done = True
            continue
        out.append(line)
    if key is not None and not done: out.append(f'{NAME}={key}')
    # create with owner-only permissions before writing anything into it
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out) + '\n')
    os.chmod(path, stat.S_IRUSR | stat.S_IWUSR)


def main(argv=None, ask=getpass.getpass, repo=REPO):
    argv = sys.argv[1:] if argv is None else argv
    path = env_path(repo)
    if is_ignored(path, repo) is False:
        print(f'STOP: {path} is not in .gitignore, so the key could be committed. Add ".env" to .gitignore first.')
        return 1
    if '--remove' in argv:
        if os.path.exists(path): write_key(None, path)
        print(f'{NAME} removed from {path}.')
        return 0
    key = ask(f'Paste your Claude API key and press Enter (nothing shows while you type): ').strip()
    err = check_key(key)
    if err:
        print(f'Not saved: {err}.')
        return 1
    write_key(key, path, os.path.join(repo, '.env.example'))
    print(f'Saved {NAME} in {path} (readable by your user only, ignored by git).')
    if '--no-ping' in argv: return 0
    from . import llm
    os.environ[NAME] = key          # this process only, so the ping uses the new key even if an old one was loaded
    r = llm.ping()
    print(json.dumps(r, indent=1))
    if not r.get('ok'):
        print('The key is saved, but the check failed: see "note" above. A wrong or revoked key gives an authentication error.')
    return 0 if r.get('ok') else 1


if __name__ == '__main__':
    sys.exit(main())
