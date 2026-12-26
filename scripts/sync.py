import subprocess
import sys
import urllib.request
from pathlib import Path

UPSTREAM_REPO = 'https://github.com/AIsouler/MyClash.git'
UPSTREAM_BASE = 'https://raw.githubusercontent.com/AIsouler/MyClash/main/Script/'
SHA_FILE = Path('upstream.sha')

TARGETS = [
    ('concordScript.js', 'Script/concordScript.js'),
    ('concordScriptLite.js', 'Script/concordScriptLite.js'),
]

OLD_PROVIDER = """      'category-ads': {
        ...domainRuleProviderBase,
        url: `${ruleSetBaseUrl}geosite/category-ads.mrs`,
        path: './ruleset/category-ads.mrs',
      },"""

NEW_PROVIDER = """      'category-ads': {
        ...domainRuleProviderBase,
        url: `${ruleSetBaseUrl}geosite/category-ads.mrs`,
        path: './ruleset/category-ads.mrs',
      },
      'adblockmihomo': {
        ...domainRuleProviderBase,
        interval: 28800,
        url: 'https://raw.githubusercontent.com/217heidai/adblockfilters/dist/adblockmihomo.mrs',
        path: './ruleset/adblockmihomo.mrs',
      },"""

OLD_RULES = """    rules: ['RULE-SET,category-ads,AdBlock'],"""

NEW_RULES = """    rules: [
      'DOMAIN-SUFFIX,jd.com,DIRECT',
      'DOMAIN-SUFFIX,360buyimg.com,DIRECT',
      'RULE-SET,category-ads,AdBlock',
      'RULE-SET,adblockmihomo,AdBlock',
    ],"""

def patch_content(content):
    if 'adblockmihomo' in content:
        return content
    if OLD_PROVIDER not in content or OLD_RULES not in content:
        raise RuntimeError('上游结构变化，补丁边界匹配失败')
    return content.replace(OLD_PROVIDER, NEW_PROVIDER).replace(OLD_RULES, NEW_RULES)

def main():
    # 记录上游最新 SHA
    sha_output = subprocess.check_output(
        ['git', 'ls-remote', UPSTREAM_REPO, 'refs/heads/main']
    ).decode('utf-8').strip()
    upstream_sha = sha_output.split()[0] if sha_output else 'unknown'
    SHA_FILE.write_text(upstream_sha + '\n', encoding='utf-8')
    print(f'上游 SHA: {upstream_sha}')

    for upstream_name, target_path in TARGETS:
        print(f'同步 {upstream_name}...')
        content = urllib.request.urlopen(UPSTREAM_BASE + upstream_name, timeout=30).read().decode('utf-8')
        content = patch_content(content)
        Path(target_path).write_text(content, encoding='utf-8')
        print(f'✅ {target_path} 完成')

if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'失败: {e}')
        sys.exit(1)
