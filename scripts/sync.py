import subprocess
import sys
import textwrap
import time
import urllib.request
from pathlib import Path

UPSTREAM_REPO = 'https://github.com/AIsouler/MyClash.git'
UPSTREAM_ROOT = 'https://raw.githubusercontent.com/AIsouler/MyClash/main/'
UPSTREAM_BASE = UPSTREAM_ROOT + 'Script/'
SHA_FILE = Path('upstream.sha')

FULL_SCRIPT = 'Script/concordScript.js'
LITE_SCRIPT = 'Script/concordScriptLite.js'

# 全部上游脚本：mihomo 两个保持上游原样，concord 两个追加本地输出后处理包装
TARGETS = [
    ('concordScript.js', FULL_SCRIPT),
    ('concordScriptLite.js', LITE_SCRIPT),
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

WRAPPER_HEADER = """\
// --- MyClash 本地定制扩展（由 scripts/sync.py 追加，请勿手改）---
// 只对 main() 返回的最终 Clash 配置做后处理，不依赖上游内部实现结构；
// 上游重构源码时，只要输出的配置字段保持兼容，本扩展即可继续工作。
const __myClashOriginalMain = main;

main = function (config) {
  const out = __myClashOriginalMain(config);
  __myClashApplyAdBlock(out);
__EHENTAI_CALL__  return out;
};
"""

ADBLOCK_FN = """\
function __myClashApplyAdBlock(out) {
  if (!out || typeof out !== 'object') return;
  const providers = out['rule-providers'];
  const rules = out.rules;
  if (!providers || !Array.isArray(rules)) return;
  // 仅当上游启用了 AdBlock 组（存在 category-ads 规则集）时追加定制内容
  if (!Object.prototype.hasOwnProperty.call(providers, 'category-ads')) return;

  providers.adblockmihomo = {
    type: 'http',
    format: 'mrs',
    interval: 28800,
    behavior: 'domain',
    url: 'https://raw.githubusercontent.com/217heidai/adblockfilters/dist/adblockmihomo.mrs',
    path: './ruleset/adblockmihomo.mrs',
  };

  if (!rules.includes('RULE-SET,adblockmihomo,AdBlock')) {
    const adsIndex = rules.findIndex(
      (rule) => typeof rule === 'string' && rule.startsWith('RULE-SET,category-ads,AdBlock'),
    );
    if (adsIndex >= 0) rules.splice(adsIndex, 0, 'RULE-SET,adblockmihomo,AdBlock');
    else rules.unshift('RULE-SET,adblockmihomo,AdBlock');
  }
  if (!rules.includes('DOMAIN-SUFFIX,360buyimg.com,DIRECT')) {
    rules.unshift('DOMAIN-SUFFIX,360buyimg.com,DIRECT');
  }
}
"""

EHENTAI_FN = """\
function __myClashApplyEHentai(out) {
  if (!out || typeof out !== 'object') return;
  const groups = out['proxy-groups'];
  const providers = out['rule-providers'];
  const rules = out.rules;
  if (!Array.isArray(groups) || !providers || !Array.isArray(rules)) return;
  // 极简国内外分流模式下不注入 EHentai 分组（该模式仅保留基础策略组）
  if (rules.includes('MATCH,默认代理')) return;

  providers.ehentai = {
    type: 'http',
    format: 'mrs',
    interval: 86400,
    behavior: 'domain',
    url: 'https://fastly.jsdelivr.net/gh/appshubcc/bett-rules@meta/geo/geosite/ehentai.mrs',
    path: './ruleset/ehentai.mrs',
  };

  if (!groups.some((group) => group && group.name === 'EHentai')) {
    // 复用现有直连分流组（Steam）作为模板，继承公共字段与当前可用策略列表
    const template =
      groups.find((group) => group && group.name === 'Steam') ||
      groups.find((group) => group && Array.isArray(group.proxies) && group.proxies.includes('直连'));
    const proxies = template ? [...template.proxies] : ['默认代理', '直连'];
    const icon =
      template && typeof template.icon === 'string'
        ? template.icon.replace(/[^/]+\\.svg$/, 'EHentai.svg')
        : 'https://fastly.jsdelivr.net/gh/AIsouler/MyClash@main/Icons/svg/EHentai.svg';
    const group = {
      ...(template || { type: 'select' }),
      name: 'EHentai',
      type: 'select',
      icon,
      proxies,
    };
    delete group['default-selected'];
    if (proxies.includes('美国')) group['default-selected'] = '美国';

    const adIndex = groups.findIndex((item) => item && item.name === 'AdBlock');
    const fallbackIndex = groups.findIndex((item) => item && item.name === '漏网之鱼');
    const insertIndex = adIndex >= 0 ? adIndex : fallbackIndex;
    if (insertIndex >= 0) groups.splice(insertIndex, 0, group);
    else groups.push(group);

    const globalGroup = groups.find((item) => item && item.name === 'GLOBAL');
    if (globalGroup && Array.isArray(globalGroup.proxies) && !globalGroup.proxies.includes('EHentai')) {
      const adGroupIndex = globalGroup.proxies.indexOf('AdBlock');
      if (adGroupIndex >= 0) globalGroup.proxies.splice(adGroupIndex, 0, 'EHentai');
      else globalGroup.proxies.push('EHentai');
    }
  }

  if (!rules.includes('RULE-SET,ehentai,EHentai')) {
    let index = rules.indexOf('RULE-SET,geolocation-!cn,默认代理');
    if (index < 0) {
      index = rules.findIndex((rule) => typeof rule === 'string' && rule.startsWith('MATCH,'));
    }
    if (index >= 0) rules.splice(index, 0, 'RULE-SET,ehentai,EHentai');
    else rules.push('RULE-SET,ehentai,EHentai');
  }
}
"""


def build_wrapper(include_ehentai):
    header = WRAPPER_HEADER.replace(
        '__EHENTAI_CALL__',
        '  __myClashApplyEHentai(out);\n' if include_ehentai else '',
    )
    parts = [header, ADBLOCK_FN]
    if include_ehentai:
        parts.append(EHENTAI_FN)
    return '\n'.join(textwrap.dedent(part).strip('\n') + '\n' for part in parts)


FULL_WRAPPER = build_wrapper(include_ehentai=False)
LITE_WRAPPER = build_wrapper(include_ehentai=True)


def fetch_text(url, attempts=3):
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            with urllib.request.urlopen(url, timeout=30) as response:
                return response.read().decode('utf-8')
        except Exception as exc:
            last_error = exc
            print(f'下载失败（第 {attempt}/{attempts} 次）: {url} -> {exc}')
            if attempt < attempts:
                time.sleep(2 * attempt)
    raise RuntimeError(f'连续 {attempts} 次下载失败: {url}: {last_error}')


def apply_customizations(content, target_path):
    if target_path == FULL_SCRIPT:
        wrapper = FULL_WRAPPER
    elif target_path == LITE_SCRIPT:
        wrapper = LITE_WRAPPER
    else:
        return content
    return content.rstrip() + '\n\n' + wrapper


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
        raw_cache[target_path] = fetch_text(UPSTREAM_BASE + upstream_name)

    for upstream_name, target_path in TARGETS:
        content = apply_customizations(raw_cache[target_path], target_path)
        Path(target_path).write_text(content, encoding='utf-8')
        print(f'✅ {target_path} 完成')

    for rel_path in TEST_FILES:
        print(f'同步 {rel_path}...')
        content = fetch_text(UPSTREAM_ROOT + rel_path)
        Path(rel_path).parent.mkdir(parents=True, exist_ok=True)
        Path(rel_path).write_text(content, encoding='utf-8')


if __name__ == '__main__':
    try:
        main()
    except Exception as e:
        print(f'失败: {e}')
        sys.exit(1)
