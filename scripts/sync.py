import subprocess
import sys
import urllib.request
from pathlib import Path

UPSTREAM_REPO = 'https://github.com/AIsouler/MyClash.git'
UPSTREAM_URL = 'https://raw.githubusercontent.com/AIsouler/MyClash/main/Script/concordScript.js'
TARGET = Path('Script/concordScript.js')
SHA_FILE = Path('upstream.sha')

def main():
    # 1. 记录上游最新 commit SHA
    sha_output = subprocess.check_output(
        ['git', 'ls-remote', UPSTREAM_REPO, 'refs/heads/main']
    ).decode('utf-8').strip()
    upstream_sha = sha_output.split()[0] if sha_output else 'unknown'
    SHA_FILE.write_text(upstream_sha + '\n', encoding='utf-8')
    print(f'上游 SHA: {upstream_sha}')

    # 2. 下载上游脚本
    content = urllib.request.urlopen(UPSTREAM_URL, timeout=30).read().decode('utf-8')

    # 3. 打补丁
    old_provider = """      'category-ads': {
        ...domainRuleProviderBase,
        url: `${ruleSetBaseUrl}geosite/category-ads.mrs`,
        path: './ruleset/category-ads.mrs',
      },"""

    new_provider = """      'category-ads': {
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

    old_rules = """    rules: ['RULE-SET,category-ads,AdBlock'],"""

    new_rules = """    rules: [
      'DOMAIN-SUFFIX,jd.com,DIRECT',
      'DOMAIN-SUFFIX,360buyimg.com,DIRECT',
      'RULE-SET,category-ads,AdBlock',
      'RULE-SET,adblockmihomo,AdBlock',
    ],"""

    if old_provider not in content or old_rules not in content:
        print('上游结构变化，补丁失败')
        sys.exit(1)

    content = content.replace(old_provider, new_provider).replace(old_rules, new_rules)
    TARGET.write_text(content, encoding='utf-8')
    print('补丁成功')

if __name__ == '__main__':
    main()
