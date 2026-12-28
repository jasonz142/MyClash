import subprocess
import sys
import urllib.request
from pathlib import Path

UPSTREAM_REPO = 'https://github.com/AIsouler/MyClash.git'
UPSTREAM_ROOT = 'https://raw.githubusercontent.com/AIsouler/MyClash/main/'
UPSTREAM_BASE = UPSTREAM_ROOT + 'Script/'
SHA_FILE = Path('upstream.sha')

# 全部上游脚本：concord 两个套用定制补丁，mihomo 两个保持上游原样
TARGETS = [
    ('concordScript.js', 'Script/concordScript.js'),
    ('concordScriptLite.js', 'Script/concordScriptLite.js'),
    ('mihomoScript.js', 'Script/mihomoScript.js'),
    ('mihomoScriptLite.js', 'Script/mihomoScriptLite.js'),
]

# 上游测试文件一并同步，避免脚本更新后测试断言过期导致 CI 变红
TEST_FILES = [
    'Test/README.md',
    'Test/dns_test.yaml',
    'Test/package.json',
    'Test/run-tests.js',
    'Test/lib/fixtures.js',
    'Test/lib/harness.js',
    'Test/lib/loader.js',
    'Test/lib/options.js',
    'Test/lib/quickjs-check.js',
    'Test/lib/scripts.js',
    'Test/suites/integration.js',
    'Test/suites/unit.js',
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
      adblockmihomo: {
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

LITE_EHENTAI_OPTION_OLD = """  Steam: true, // Steam游戏平台
  AdBlock: true, // 广告拦截"""

LITE_EHENTAI_OPTION_NEW = """  Steam: true, // Steam游戏平台
  EHentai: true, // E-Hentai网站
  AdBlock: true, // 广告拦截"""

LITE_EHENTAI_GROUP_OLD = """  {
    name: 'AdBlock',
    baseOption: selectBaseOption,
    reject: true,
    priority: true,"""

LITE_EHENTAI_GROUP_NEW = """  {
    name: 'EHentai',
    baseOption: selectBaseOption,
    direct: true,
    defaultSelected: '美国',
    providers: {
      ehentai: {
        ...domainRuleProviderBase,
        url: `${ruleSetBaseUrl}geosite/ehentai.mrs`,
        path: './ruleset/ehentai.mrs',
      },
    },
    icon: `${iconBaseUrl}EHentai.svg`,
    rules: ['RULE-SET,ehentai,EHentai'],
  },
  {
    name: 'AdBlock',
    baseOption: selectBaseOption,
    reject: true,
    priority: true,"""

def patch_adblock(content):
    if 'adblockmihomo' in content:
        return content
    if OLD_PROVIDER not in content or OLD_RULES not in content:
        raise RuntimeError('上游结构变化，补丁边界匹配失败')
    return content.replace(OLD_PROVIDER, NEW_PROVIDER).replace(OLD_RULES, NEW_RULES)

def patch_lite_ehentai(content):
    if 'EHentai' in content:
        return content
    if LITE_EHENTAI_OPTION_OLD not in content or LITE_EHENTAI_GROUP_OLD not in content:
        raise RuntimeError('精简版结构变化，EHentai 补丁边界匹配失败')
    return content.replace(LITE_EHENTAI_OPTION_OLD, LITE_EHENTAI_OPTION_NEW, 1).replace(
        LITE_EHENTAI_GROUP_OLD, LITE_EHENTAI_GROUP_NEW, 1
    )

def patch_content(content, target_path=None):
    # 只对 concord 脚本打定制补丁，mihomo 脚本保持上游原样
    if target_path and target_path.startswith('Script/concord'):
        content = patch_adblock(content)
        if target_path == 'Script/concordScriptLite.js':
            content = patch_lite_ehentai(content)
    return content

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
        content = patch_content(content, target_path)
        Path(target_path).write_text(content, encoding='utf-8')
        print(f'✅ {target_path} 完成')

    for rel_path in TEST_FILES:
        print(f'同步 {rel_path}...')
        content = urllib.request.urlopen(UPSTREAM_ROOT + rel_path, timeout=30).read().decode('utf-8')
        Path(rel_path).parent.mkdir(parents=True, exist_ok=True)
        Path(rel_path).write_text(content, encoding='utf-8')

if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'失败: {e}')
        sys.exit(1)
