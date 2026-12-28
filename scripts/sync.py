import re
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

def patch_adblock(content):
    if 'adblockmihomo' in content:
        return content
    if OLD_PROVIDER not in content or OLD_RULES not in content:
        raise RuntimeError('上游结构变化，补丁边界匹配失败')
    return content.replace(OLD_PROVIDER, NEW_PROVIDER).replace(OLD_RULES, NEW_RULES)

def extract_ehentai_group(full_content):
    """从上游全量版提取 EHentai 分组代码块（含最新规则集地址/图标等配置）。"""
    lines = full_content.splitlines()
    name_idx = next(
        (i for i, line in enumerate(lines) if re.match(r"^\s*name:\s*['\"]EHentai['\"],\s*$", line)),
        None,
    )
    if name_idx is None:
        raise RuntimeError('上游全量版缺少 EHentai 分组，无法同步到精简版')

    start = name_idx
    while start >= 0 and not re.match(r'^[ \t]*\{[ \t]*$', lines[start]):
        start -= 1
    if start < 0:
        raise RuntimeError('未能定位上游全量版 EHentai 分组起始位置')

    indent = re.match(r'^([ \t]*)', lines[start]).group(1)
    close_re = re.compile(r'^' + re.escape(indent) + r'\},?[ \t]*$')
    end = name_idx + 1
    while end < len(lines) and not close_re.match(lines[end]):
        end += 1
    if end >= len(lines):
        raise RuntimeError('未能定位上游全量版 EHentai 分组结束位置')

    block = lines[start : end + 1]
    if not block[-1].rstrip().endswith(','):
        block[-1] = block[-1].rstrip() + ','
    return block, indent

def patch_lite_ehentai(content, full_content=None):
    # 上游精简版若已自带 EHentai 分组，则无需重复注入
    if re.search(r"^\s*name:\s*['\"]EHentai['\"],", content, re.M):
        return content
    if full_content is None:
        raise RuntimeError('缺少上游全量版内容，无法提取 EHentai 分组')

    group_lines, src_indent = extract_ehentai_group(full_content)
    lines = content.splitlines()

    # 1) 在 ruleOptionsEnable 中补 EHentai 开关
    if not re.search(r'^\s*EHentai:\s*true,', content, re.M):
        option_anchor = next(
            (i for i, line in enumerate(lines) if re.match(r'^\s*Steam:\s*(?:true|false),', line)),
            None,
        )
        insert_after = True
        if option_anchor is None:
            option_anchor = next(
                (i for i, line in enumerate(lines) if re.match(r'^\s*AdBlock:\s*(?:true|false),', line)),
                None,
            )
            insert_after = False
        if option_anchor is None:
            raise RuntimeError('精简版结构变化，未能定位 ruleOptionsEnable 开关插入位置')
        indent = re.match(r'^([ \t]*)', lines[option_anchor]).group(1)
        option_line = f'{indent}EHentai: true, // E-Hentai网站'
        lines.insert(option_anchor + 1 if insert_after else option_anchor, option_line)

    # 2) 在 AdBlock 分组前插入从全量版提取的 EHentai 分组
    ad_name_idx = next(
        (i for i, line in enumerate(lines) if re.match(r"^\s*name:\s*['\"]AdBlock['\"],", line)),
        None,
    )
    if ad_name_idx is None:
        raise RuntimeError('精简版结构变化，未能定位 AdBlock 分组位置')
    start = ad_name_idx
    while start >= 0 and not re.match(r'^[ \t]*\{[ \t]*$', lines[start]):
        start -= 1
    if start < 0:
        raise RuntimeError('未能定位精简版 AdBlock 分组起始位置')
    dst_indent = re.match(r'^([ \t]*)', lines[start]).group(1)
    reindented = []
    for line in group_lines:
        if not line.strip():
            reindented.append(line)
        elif line.startswith(src_indent):
            reindented.append(dst_indent + line[len(src_indent) :])
        else:
            reindented.append(dst_indent + line.lstrip())
    lines[start:start] = reindented

    return '\n'.join(lines) + ('\n' if content.endswith('\n') else '')

def patch_content(content, target_path=None, full_content=None):
    # 只对 concord 脚本打定制补丁，mihomo 脚本保持上游原样
    if target_path and target_path.startswith('Script/concord'):
        content = patch_adblock(content)
        if target_path == 'Script/concordScriptLite.js':
            content = patch_lite_ehentai(content, full_content)
    return content

def main():
    # 记录上游最新 SHA
    sha_output = subprocess.check_output(
        ['git', 'ls-remote', UPSTREAM_REPO, 'refs/heads/main']
    ).decode('utf-8').strip()
    upstream_sha = sha_output.split()[0] if sha_output else 'unknown'
    SHA_FILE.write_text(upstream_sha + '\n', encoding='utf-8')
    print(f'上游 SHA: {upstream_sha}')

    raw_cache = {}
    for upstream_name, target_path in TARGETS:
        print(f'同步 {upstream_name}...')
        raw_cache[target_path] = urllib.request.urlopen(
            UPSTREAM_BASE + upstream_name, timeout=30
        ).read().decode('utf-8')

    full_upstream = raw_cache['Script/concordScript.js']
    for _, target_path in TARGETS:
        content = patch_content(raw_cache[target_path], target_path, full_upstream)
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
