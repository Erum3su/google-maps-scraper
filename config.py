# Google Maps Scraper 配置文件
# 命令行参数优先，此文件作为默认值

# 搜索关键词（如：餐厅、牙医诊所、律师事务所、健身房）
SEARCH_QUERY = "餐厅"

# 目标城市
LOCATION = "上海"

# 每次采集上限
MAX_RESULTS = 100

# 语言（zh-CN / en）
LANGUAGE = "zh-CN"

# 排除连锁品牌关键字（追加到 scraper.py 的 EXCLUDE_CHAINS 之后）
EXTRA_EXCLUDE_CHAINS = [
    # "海底捞",
    # "瑞幸",
]
