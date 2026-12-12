#!/usr/bin/env ruby
# frozen_string_literal: true
require 'yaml'

config_file = ARGV[0]
exit 0 unless config_file && File.exist?(config_file)

data = YAML.load_file(config_file)
proxies = data['proxies'].is_a?(Array) ? data['proxies'] : []
exit 0 if proxies.empty?

INFO_RE = /(?:traffic|expire|剩余|到期|套餐|官网|重置|流量|过期|网址|通知|群组|频道|客服|过滤)/i

real_nodes = proxies.map { |p| p['name'].to_s }.reject { |n| n.empty? || n.match?(INFO_RE) }
real_nodes = proxies.map { |p| p['name'].to_s }.reject(&:empty?) if real_nodes.empty?

region_defs = [
  ['🇭🇰 香港节点', /香港|🇭🇰|\bHK\b|Hong\s*Kong/i],
  ['🇯🇵 日本节点', /日本|🇯🇵|\bJP\b|Japan|东京|大阪/i],
  ['🇸🇬 新加坡节点', /新加坡|狮城|🇸🇬|\bSG\b|Singapore/i],
  ['🇹🇼 台湾节点', /台湾|台灣|🇹🇼|\bTW\b|Taiwan|台北|新北/i],
  ['🇺🇸 美国节点', /美国|美國|🇺🇸|\bUS\b|United\s*States|洛杉矶|硅谷|西雅图|纽约/i],
  ['🇰🇷 韩国节点', /韩国|韓國|🇰🇷|\bKR\b|Korea|首尔/i],
  ['🇪🇺 欧洲节点', /英国|德国|法国|荷兰|意大利|西班牙|乌克兰|摩尔多瓦|匈牙利|土耳其|瑞士|瑞典|波兰|芬兰|爱尔兰|欧洲|🇬🇧|🇩🇪|🇫🇷|🇳🇱|🇮🇹|🇪🇸|🇺🇦|🇲🇩|🇭🇺|🇹🇷|\bUK\b|\bDE\b|\bFR\b|\bNL\b/i],
]

matched_any = []
region_groups = []
available_regions = []

region_defs.each do |gname, regex|
  nodes = real_nodes.select { |n| n.match?(regex) }
  next if nodes.empty?
  matched_any.concat(nodes)
  available_regions << gname
  region_groups << {
    'name' => gname,
    'type' => 'url-test',
    'url' => 'https://www.gstatic.com/generate_204',
    'interval' => 300,
    'tolerance' => 50,
    'proxies' => nodes
  }
end

other_nodes = real_nodes - matched_any
unless other_nodes.empty?
  available_regions << '🌐 其他地区'
  region_groups << {
    'name' => '🌐 其他地区',
    'type' => 'select',
    'proxies' => other_nodes
  }
end

def pick_existing(list, valid_set)
  res = list.select { |x| x == 'DIRECT' || x == 'REJECT' || valid_set.include?(x) }.uniq
  res.empty? ? ['🚀 节点选择'] : res
end

non_hk_regions = available_regions.reject { |r| r == '🇭🇰 香港节点' }
valid_regions = available_regions

# Core + Service Groups
all_groups = []

# 1. Main Select
all_groups << {
  'name' => '🚀 节点选择',
  'type' => 'select',
  'proxies' => ['♻️ 自动选择', '🔯 故障转移'] + valid_regions + ['DIRECT'] + real_nodes
}

# 2. Auto url-test
all_groups << {
  'name' => '♻️ 自动选择',
  'type' => 'url-test',
  'url' => 'https://www.gstatic.com/generate_204',
  'interval' => 300,
  'tolerance' => 50,
  'proxies' => real_nodes
}

# 3. Fallback
fallback_list = pick_existing(['🇭🇰 香港节点', '🇯🇵 日本节点', '🇸🇬 新加坡节点', '🇹🇼 台湾节点', '🇺🇸 美国节点'] + valid_regions, valid_regions)
all_groups << {
  'name' => '🔯 故障转移',
  'type' => 'fallback',
  'url' => 'https://www.gstatic.com/generate_204',
  'interval' => 300,
  'proxies' => fallback_list
}

core_and_regions = ['🚀 节点选择', '♻️ 自动选择', '🔯 故障转移'] + valid_regions

# Service Groups
service_specs = [
  # TikTok: default JP -> TW -> SG -> US -> KR -> EU -> Other -> Main (exclude HK by default)
  ['🎵 TikTok', pick_existing(['🇯🇵 日本节点', '🇹🇼 台湾节点', '🇸🇬 新加坡节点', '🇺🇸 美国节点', '🇰🇷 韩国节点', '🇪🇺 欧洲节点', '🌐 其他地区'] + non_hk_regions, valid_regions) + ['🚀 节点选择']],
  # Independent AI selectors, inheriting the current JP-first policy
  *['🧠 GPT', '✨ Gemini', '🎨 Muse', '🚀 Grok', '🟠 Claude'].map { |name| [name, pick_existing(['🇯🇵 日本节点', '🇺🇸 美国节点', '🇸🇬 新加坡节点', '🇹🇼 台湾节点'] + non_hk_regions, valid_regions) + ['🚀 节点选择']] },
  # Other AI services
  ['🤖 AI 服务', pick_existing(['🇺🇸 美国节点', '🇯🇵 日本节点', '🇸🇬 新加坡节点', '🇹🇼 台湾节点', '🇰🇷 韩国节点', '🇪🇺 欧洲节点', '🌐 其他地区'] + non_hk_regions, valid_regions) + ['🚀 节点选择']],
  ['📹 YouTube', ['🚀 节点选择', '♻️ 自动选择'] + valid_regions],
  ['🎥 Netflix', pick_existing(['🇸🇬 新加坡节点', '🇭🇰 香港节点', '🇯🇵 日本节点', '🇹🇼 台湾节点', '🇺🇸 美国节点', '🇪🇺 欧洲节点'], valid_regions) + ['🚀 节点选择']],
  ['🏰 Disney+', pick_existing(['🇸🇬 新加坡节点', '🇭🇰 香港节点', '🇯🇵 日本节点', '🇹🇼 台湾节点', '🇺🇸 美国节点'], valid_regions) + ['🚀 节点选择']],
  ['🎬 HBO Max', pick_existing(['🇺🇸 美国节点', '🇹🇼 台湾节点', '🇸🇬 新加坡节点', '🇭🇰 香港节点', '🇯🇵 日本节点'], valid_regions) + ['🚀 节点选择']],
  ['📺 巴哈姆特', pick_existing(['🇹🇼 台湾节点', '🇭🇰 香港节点'], valid_regions) + ['🚀 节点选择']],
  ['📺 哔哩哔哩', ['DIRECT'] + pick_existing(['🇭🇰 香港节点', '🇹🇼 台湾节点'], valid_regions)],
  ['🎶 Spotify', ['🚀 节点选择'] + pick_existing(['🇺🇸 美国节点', '🇯🇵 日本节点', '🇸🇬 新加坡节点', '🇭🇰 香港节点', '🇹🇼 台湾节点'], valid_regions) + ['DIRECT']],
  ['📲 Telegram', ['🚀 节点选择'] + pick_existing(['🇸🇬 新加坡节点', '🇭🇰 香港节点', '🇯🇵 日本节点', '🇹🇼 台湾节点', '🇺🇸 美国节点'], valid_regions)],
  ['🐦 X / Twitter', ['🚀 节点选择'] + pick_existing(['🇯🇵 日本节点', '🇺🇸 美国节点', '🇸🇬 新加坡节点', '🇭🇰 香港节点', '🇹🇼 台湾节点'], valid_regions)],
  ['💬 Discord', ['🚀 节点选择'] + pick_existing(['🇯🇵 日本节点', '🇸🇬 新加坡节点', '🇺🇸 美国节点', '🇭🇰 香港节点', '🇹🇼 台湾节点'], valid_regions)],
  ['🐙 GitHub', ['🚀 节点选择', '♻️ 自动选择'] + pick_existing(['🇭🇰 香港节点', '🇯🇵 日本节点', '🇸🇬 新加坡节点', '🇺🇸 美国节点'], valid_regions) + ['DIRECT']],
  ['🔍 Google', ['🚀 节点选择', '♻️ 自动选择'] + pick_existing(['🇺🇸 美国节点', '🇯🇵 日本节点', '🇸🇬 新加坡节点', '🇭🇰 香港节点', '🇹🇼 台湾节点'], valid_regions)],
  ['🪟 Microsoft', ['DIRECT', '🚀 节点选择'] + pick_existing(['🇺🇸 美国节点', '🇭🇰 香港节点', '🇯🇵 日本节点', '🇸🇬 新加坡节点'], valid_regions)],
  ['🍎 Apple', ['DIRECT', '🚀 节点选择'] + pick_existing(['🇺🇸 美国节点', '🇭🇰 香港节点', '🇯🇵 日本节点', '🇸🇬 新加坡节点'], valid_regions)],
  ['🎮 游戏平台', ['DIRECT', '🚀 节点选择'] + pick_existing(['🇭🇰 香港节点', '🇯🇵 日本节点', '🇸🇬 新加坡节点', '🇹🇼 台湾节点', '🇺🇸 美国节点'], valid_regions)],
  ['💳 PayPal', pick_existing(['🇺🇸 美国节点'], valid_regions) + ['🚀 节点选择'] + pick_existing(['🇭🇰 香港节点', '🇯🇵 日本节点', '🇸🇬 新加坡节点'], valid_regions) + ['DIRECT']],
  ['🐟 漏网之鱼', ['🚀 节点选择', '♻️ 自动选择', 'DIRECT'] + valid_regions],
]

# Manual pinning is scoped to this selector; never change shared URLTest groups.
managed = %w[GPT Gemini Muse Grok Claude Google YouTube Telegram GitHub TikTok Netflix]
service_specs.each do |name, list|
  if managed.include?(name.split(' ',2).last) || name == '🤖 AI 服务'
    list = list + region_groups.select { |r| r['type'] == 'url-test' && list.include?(r['name']) }.flat_map { |r| r['proxies'] }
  end
  all_groups << {
    'name' => name,
    'type' => 'select',
    'proxies' => list.uniq
  }
end

# Append Region Groups at bottom
all_groups.concat(region_groups)
data['proxy-groups'] = all_groups

# Rule Providers (MetaCubeX mrs binary sets via jsDelivr)
base = 'https://cdn.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@meta/geo'
mrs_providers = {
  'private_domain'     => ['domain', "#{base}/geosite/private.mrs"],
  'private_ip'         => ['ipcidr', "#{base}/geoip/private.mrs"],
  'steam_cn'           => ['domain', "#{base}/geosite/steam@cn.mrs"],
  'games_cn'           => ['domain', "#{base}/geosite/category-games@cn.mrs"],
  'apple_cn'           => ['domain', "#{base}/geosite/apple-cn.mrs"],
  'openai_domain'      => ['domain', "#{base}/geosite/openai.mrs"],
  'anthropic_domain'   => ['domain', "#{base}/geosite/anthropic.mrs"],
  'gemini_domain'      => ['domain', "#{base}/geosite/google-gemini.mrs"],
  'ai_noncn_domain'    => ['domain', "#{base}/geosite/category-ai-!cn.mrs"],
  'tiktok_domain'      => ['domain', "#{base}/geosite/tiktok.mrs"],
  'youtube_domain'     => ['domain', "#{base}/geosite/youtube.mrs"],
  'netflix_domain'     => ['domain', "#{base}/geosite/netflix.mrs"],
  'netflix_ip'         => ['ipcidr', "#{base}/geoip/netflix.mrs"],
  'disney_domain'      => ['domain', "#{base}/geosite/disney.mrs"],
  'hbo_domain'         => ['domain', "#{base}/geosite/hbo.mrs"],
  'bahamut_domain'     => ['domain', "#{base}/geosite/bahamut.mrs"],
  'bilibili_domain'    => ['domain', "#{base}/geosite/bilibili.mrs"],
  'spotify_domain'     => ['domain', "#{base}/geosite/spotify.mrs"],
  'telegram_domain'    => ['domain', "#{base}/geosite/telegram.mrs"],
  'telegram_ip'        => ['ipcidr', "#{base}/geoip/telegram.mrs"],
  'twitter_domain'     => ['domain', "#{base}/geosite/twitter.mrs"],
  'discord_domain'     => ['domain', "#{base}/geosite/discord.mrs"],
  'github_domain'      => ['domain', "#{base}/geosite/github.mrs"],
  'paypal_domain'      => ['domain', "#{base}/geosite/paypal.mrs"],
  'google_domain'      => ['domain', "#{base}/geosite/google.mrs"],
  'google_ip'          => ['ipcidr', "#{base}/geoip/google.mrs"],
  'microsoft_domain'   => ['domain', "#{base}/geosite/microsoft.mrs"],
  'apple_domain'       => ['domain', "#{base}/geosite/apple.mrs"],
  'steam_domain'       => ['domain', "#{base}/geosite/steam.mrs"],
  'games_domain'       => ['domain', "#{base}/geosite/category-games.mrs"],
  'geolocation_noncn'  => ['domain', "#{base}/geosite/geolocation-!cn.mrs"],
  'cn_domain'          => ['domain', "#{base}/geosite/cn.mrs"],
  'cn_ip'              => ['ipcidr', "#{base}/geoip/cn.mrs"],
}

existing_rp = data['rule-providers'].is_a?(Hash) ? data['rule-providers'] : {}
mrs_providers.each do |k, (behavior, url)|
  existing_rp[k] = {
    'type' => 'http',
    'interval' => 43200,
    'behavior' => behavior,
    'format' => 'mrs',
    'url' => url,
    'path' => "./rule_provider/#{k}.mrs"
  }
end
data['rule-providers'] = existing_rp

# Rules in strict priority order
data['rules'] = [
  # 1. Private & LAN
  'RULE-SET,private_domain,DIRECT',
  'RULE-SET,private_ip,DIRECT,no-resolve',

  # 2. China CDN fast-path (Steam downloads, domestic games, Apple CN)
  'RULE-SET,steam_cn,DIRECT',
  'RULE-SET,games_cn,DIRECT',
  'RULE-SET,apple_cn,DIRECT',

  # 3. AI platform domains before generic providers
  'DOMAIN-SUFFIX,chatgpt.com,🧠 GPT',
  'DOMAIN-SUFFIX,openai.com,🧠 GPT',
  'DOMAIN-SUFFIX,oaistatic.com,🧠 GPT',
  'DOMAIN-SUFFIX,oaiusercontent.com,🧠 GPT',
  'DOMAIN-SUFFIX,gemini.google.com,✨ Gemini',
  'DOMAIN-SUFFIX,aistudio.google.com,✨ Gemini',
  'DOMAIN-SUFFIX,generativelanguage.googleapis.com,✨ Gemini',
  'DOMAIN-SUFFIX,antigravity.google,✨ Gemini',
  'DOMAIN-SUFFIX,antigravity-unleash.goog,✨ Gemini',
  'DOMAIN-SUFFIX,antigravity-pa.googleapis.com,✨ Gemini',
  'DOMAIN-SUFFIX,antigravity.googleapis.com,✨ Gemini',
  'DOMAIN-SUFFIX,cloudcode-pa.googleapis.com,✨ Gemini',
  'DOMAIN-SUFFIX,daily-cloudcode-pa.googleapis.com,✨ Gemini',
  'DOMAIN-SUFFIX,aicode.googleapis.com,✨ Gemini',
  'DOMAIN-SUFFIX,notebooklm.google.com,✨ Gemini',
  'DOMAIN-SUFFIX,muse.ai,🎨 Muse',
  'DOMAIN-SUFFIX,x.ai,🚀 Grok',
  'DOMAIN-SUFFIX,grok.com,🚀 Grok',
  'DOMAIN-SUFFIX,anthropic.com,🟠 Claude',
  'DOMAIN-SUFFIX,claude.ai,🟠 Claude',
  'DOMAIN-SUFFIX,claude.com,🟠 Claude',
  'DOMAIN-SUFFIX,copilot.microsoft.com,🤖 AI 服务',
  'DOMAIN-SUFFIX,githubcopilot.com,🤖 AI 服务',
  'DOMAIN-SUFFIX,cursor.sh,🤖 AI 服务',
  'DOMAIN-SUFFIX,cursor.com,🤖 AI 服务',
  'DOMAIN-SUFFIX,perplexity.ai,🤖 AI 服务',
  'RULE-SET,openai_domain,🧠 GPT',
  'RULE-SET,anthropic_domain,🟠 Claude',
  'RULE-SET,gemini_domain,✨ Gemini',
  'RULE-SET,ai_noncn_domain,🤖 AI 服务',

  # 4. TikTok (supplemental + full geosite)
  'DOMAIN-SUFFIX,tiktok.com,🎵 TikTok',
  'DOMAIN-SUFFIX,tiktokv.com,🎵 TikTok',
  'DOMAIN-SUFFIX,tiktokv.us,🎵 TikTok',
  'DOMAIN-SUFFIX,tiktokcdn.com,🎵 TikTok',
  'DOMAIN-SUFFIX,tiktokcdn-us.com,🎵 TikTok',
  'DOMAIN-SUFFIX,musical.ly,🎵 TikTok',
  'DOMAIN-KEYWORD,tiktok,🎵 TikTok',
  'RULE-SET,tiktok_domain,🎵 TikTok',

  # 5. Streaming & Social & Dev & Finance
  'RULE-SET,youtube_domain,📹 YouTube',
  'RULE-SET,netflix_domain,🎥 Netflix',
  'RULE-SET,netflix_ip,🎥 Netflix,no-resolve',
  'RULE-SET,disney_domain,🏰 Disney+',
  'RULE-SET,hbo_domain,🎬 HBO Max',
  'RULE-SET,bahamut_domain,📺 巴哈姆特',
  'RULE-SET,bilibili_domain,📺 哔哩哔哩',
  'RULE-SET,spotify_domain,🎶 Spotify',
  'RULE-SET,telegram_domain,📲 Telegram',
  'RULE-SET,telegram_ip,📲 Telegram,no-resolve',
  'RULE-SET,twitter_domain,🐦 X / Twitter',
  'RULE-SET,discord_domain,💬 Discord',
  'RULE-SET,github_domain,🐙 GitHub',
  'RULE-SET,paypal_domain,💳 PayPal',

  # 6. Big Tech & Games
  'RULE-SET,google_domain,🔍 Google',
  'RULE-SET,google_ip,🔍 Google,no-resolve',
  'RULE-SET,microsoft_domain,🪟 Microsoft',
  'RULE-SET,apple_domain,🍎 Apple',
  'RULE-SET,steam_domain,🎮 游戏平台',
  'RULE-SET,games_domain,🎮 游戏平台',

  # 7. General Overseas & China Split
  'RULE-SET,geolocation_noncn,🚀 节点选择',
  'RULE-SET,cn_domain,DIRECT',
  'RULE-SET,cn_ip,DIRECT',

  # 8. Final Catch-all
  'MATCH,🐟 漏网之鱼'
]

# Dedicated probe identities are restricted to the two diagnostic hosts.
keys = '/etc/openclash/custom/proxywatch.keys'
if File.file?(keys)
  auth = Array(data['authentication']).reject { |v| v.start_with?('pwprobe_') }
  filters = []
  File.readlines(keys, chomp: true).each_with_index do |line, index|
    group, token = line.split(':', 2)
    next unless all_groups.any? { |g| g['name'] == group }
    user = "pwprobe_#{index}"
    auth << "#{user}:#{token}"
    %w[www.cloudflare.com ip.guide].each do |host|
      filters << "AND,((IN-USER,#{user}),(DOMAIN,#{host}),(DST-PORT,443)),#{group}"
    end
    filters << "IN-USER,#{user},REJECT"
  end
  data['authentication'] = auth
  data['rules'] = filters + data['rules']
end

File.write(config_file, YAML.dump(data))
