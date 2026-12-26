import sys
import urllib.request
from pathlib import Path

UPSTREAM_URL = 'https://raw.githubusercontent.com/AIsouler/MyClash/main/Script/concordScript.js'
TARGET = Path('Script/concordScript.js')

def main():
    content = urllib.request.urlopen(UPSTREAM_URL, timeout=30).read().decode('utf-8')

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
