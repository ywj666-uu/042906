# 数字孪生个人碳账本 (Digital Twin Personal Carbon Ledger)

一个完整的Python系统，用于追踪、计算和管理个人碳足迹。

## 功能特性

### 1. 数据抓取模块
- **支付宝账单抓取** - 模拟API抓取用户消费账单
- **微信账单抓取** - 模拟API抓取微信支付账单
- **智能家居能耗抓取** - 空调、冰箱、灯、电视等设备能耗数据
- **出行APP抓取** - 滴滴、高德、12306等出行记录

### 2. 碳排放计算模块
- **NLP文本识别** - 自动识别消费分类和碳排放因子
- **碳排放因子库** - 基于IPCC AR6和中国官方数据
- **支持多种类型** - 交易、出行、能源消耗

### 3. 预测模块
- **蒙特卡洛模拟** - 基于历史数据预测未来碳足迹
- **多情景分析** - 乐观、悲观、基准情景
- **趋势分析** - 分析碳排放变化趋势

### 4. 信用评级模块
- **多维度评分** - 碳排水平、趋势、低碳行为、消费模式、碳意识
- **评级体系** - AAA (850-900) 到 C (0-599)
- **改进建议** - 个性化低碳建议

### 5. 碳交易对接模块
- **碳额度管理** - 获取、存储、交易碳额度
- **绿色权益兑换** - 咖啡券、购物卡、视频会员等
- **环保项目捐赠** - 治沙造林、雨林保护等8个项目

## 安装

```bash
pip install -r requirements.txt
```

## 快速开始

### 1. 启动API服务

```bash
python main.py
```

或使用uvicorn:

```bash
uvicorn main:app --host 0.0.0.0 --port 8000
```

### 2. 访问API文档

启动服务后访问:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### 3. 使用示例

```python
from carbon_ledger import (
    CarbonCalculator,
    MonteCarloPredictor,
    CreditRatingSystem,
    GreenRewardSystem,
    DonationManager,
    CarbonCreditManager
)

# 初始化计算器
calculator = CarbonCalculator()

# 计算交易的碳排放量
transaction = {
    "title": "星巴克咖啡",
    "amount": 35.0,
    "created_time": "2024-01-15 09:30:00"
}

result = calculator.calculate_transaction(transaction)
print(f"碳排放量: {result.emissions_kg} kg CO2e")
print(f"分类: {result.category} - {result.subcategory}")
```

## API接口

### 碳排放量计算
- `POST /api/carbon/calculate/transaction` - 计算单笔交易
- `POST /api/carbon/calculate/travel` - 计算出行
- `POST /api/carbon/calculate/energy` - 计算能源消耗
- `POST /api/carbon/batch` - 批量计算

### 预测分析
- `POST /api/prediction/forecast` - 蒙特卡洛预测
- `POST /api/prediction/scenarios` - 多情景预测
- `POST /api/trend/analyze` - 趋势分析

### 信用评级
- `POST /api/rating/calculate` - 计算信用评级

### 碳交易
- `GET /api/trading/credits` - 获取碳额度余额
- `GET /api/trading/rewards` - 获取可兑换权益
- `POST /api/trading/rewards/redeem` - 兑换权益
- `GET /api/trading/donation/projects` - 获取捐赠项目
- `POST /api/trading/donation` - 捐赠碳额度

## 项目结构

```
carbon_ledger/
├── api/                      # API接口模块
│   ├── __init__.py
│   ├── main.py              # FastAPI主应用
│   └── routes.py            # 路由定义
├── carbon_calculator/       # 碳排放计算模块
│   ├── __init__.py
│   ├── calculator.py        # 核心计算器
│   ├── carbon_factors.py    # 碳排放因子库
│   └── nlp_recognizer.py    # NLP文本识别
├── carbon_trading/          # 碳交易对接模块
│   ├── __init__.py
│   ├── carbon_credits.py    # 碳额度管理
│   ├── carbon_trading.py    # 交易客户端
│   ├── green_rewards.py     # 绿色权益
│   └── donation.py          # 捐赠管理
├── credit_rating/           # 信用评级模块
│   ├── __init__.py
│   └── credit_rating.py     # 评级系统
├── data_fetchers/           # 数据抓取模块
│   ├── __init__.py
│   ├── base_fetcher.py      # 基类
│   ├── alipay_fetcher.py    # 支付宝
│   ├── wechat_fetcher.py    # 微信
│   ├── smart_home_fetcher.py # 智能家居
│   └── travel_fetcher.py    # 出行APP
├── prediction/              # 预测模块
│   ├── __init__.py
│   ├── monte_carlo.py       # 蒙特卡洛模拟
│   └── trend_analyzer.py    # 趋势分析
└── __init__.py
```

## 碳排放因子来源

- IPCC AR6 (Intergovernmental Panel on Climate Change)
- 中国省级温室气体清单编制指南
- 国家发改委《省级温室气体清单编制指南（试行）》
- 中国电力企业联合会数据

## 注意事项

1. **模拟数据**：当前数据抓取模块提供模拟数据，实际使用时需要对接真实API
2. **NLP识别**：当前使用关键词匹配方案，可替换为更强大的NLP模型（如spaCy、BERT）
3. **碳交易接口**：当前为模拟模式，实际使用时需要对接真实碳交易市场API

## 许可证

MIT License
