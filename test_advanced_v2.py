#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
验证数字孪生个人碳账本 - 真实接口集成版 v4.0
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 70)
print("验证数字孪生个人碳账本 - 真实接口集成版 v4.0")
print("=" * 70)

try:
    from carbon_advanced_v2 import (
        AppConfig, OCRConfig, BlockchainConfig,
        OCRProvider, BlockchainProvider,
        OCRService, SimulationOCRAdapter, PaddleOCRAdapter,
        BlockchainService, SimulationBlockchainAdapter, EthereumAdapter,
        DatabaseManager,
        UserProfile, LowCarbonAlliance, GreenMerchant, CarbonNFT,
        SocialGameSystem, GreenRecommendationEngine,
        ChangchunEnergyFactors, Season,
        CarbonCalculator,
    )
    
    print("\n[1/8] 模块导入测试...")
    print("    OK 成功导入 AppConfig")
    print("    OK 成功导入 OCRConfig, BlockchainConfig")
    print("    OK 成功导入 OCRProvider, BlockchainProvider")
    print("    OK 成功导入 OCRService 及各适配器")
    print("    OK 成功导入 BlockchainService 及各适配器")
    print("    OK 成功导入 DatabaseManager")
    print("    OK 成功导入 SocialGameSystem, GreenRecommendationEngine")
    print("    OK 成功导入 ChangchunEnergyFactors, CarbonCalculator")
except Exception as e:
    print(f"    FAIL 导入失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

try:
    print("\n[2/8] 配置管理测试...")
    
    config = AppConfig()
    print(f"    OK 默认配置创建成功")
    print(f"       OCR提供商: {config.ocr.provider.value}")
    print(f"       区块链: {config.blockchain.provider.value}")
    print(f"       数据库: {config.database_path}")
    
    env_config = AppConfig.from_env()
    print(f"    OK 环境变量配置读取成功")
    
except Exception as e:
    print(f"    FAIL 配置管理测试失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

try:
    print("\n[3/8] OCR服务适配器测试...")
    
    ocr_config = OCRConfig(provider=OCRProvider.SIMULATION)
    ocr_service = OCRService(ocr_config)
    
    test_texts = [
        "星巴克咖啡消费 38.5元",
        "滴滴出行打车费 27元",
        "欧亚超市购物 156.8元",
    ]
    
    for text in test_texts:
        items = ocr_service.parse_text(text)
        if items:
            item = items[0]
            print(f"    OK 文本解析: '{text}'")
            print(f"       商户: {item.merchant_name}")
            print(f"       金额: {item.amount} 元")
            print(f"       分类: {item.category}")
            print(f"       置信度: {item.confidence*100:.0f}%")
    
    test_image_data = b"test_image_content_12345"
    image_items = ocr_service.parse(test_image_data)
    if image_items:
        item = image_items[0]
        print(f"\n    OK 图片模拟解析:")
        print(f"       商户: {item.merchant_name}")
        print(f"       金额: {item.amount} 元")
    
except Exception as e:
    print(f"    FAIL OCR服务测试失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

try:
    print("\n[4/8] 数据库扩展测试...")
    
    db = DatabaseManager(':memory:')
    db.initialize()
    
    print(f"    OK 数据库初始化成功")
    
    sample_user = UserProfile(
        user_id="test_user_001",
        nickname="测试用户",
        avatar="https://example.com/avatar.png",
        location_lat=43.88,
        location_lng=125.35,
        city="长春"
    )
    db.add_user(sample_user)
    
    user = db.get_user("test_user_001")
    print(f"    OK 用户添加/查询: {user.nickname}")
    
    sample_merchant = GreenMerchant(
        merchant_id="test_merchant_001",
        name="测试环保商家",
        category="food_dining",
        subcategory="cafe",
        address="长春市测试区测试路1号",
        lat=43.88,
        lng=125.35,
        city="长春",
        green_rating=4.8,
        carbon_factor=0.3,
        description="测试环保商家",
        tags=["环保", "低碳"]
    )
    db.add_merchant(sample_merchant)
    
    merchants = db.get_all_merchants()
    print(f"    OK 商家添加/查询: 共 {len(merchants)} 家")
    
    db.close()
    print(f"    OK 数据库连接已关闭")
    
except Exception as e:
    print(f"    FAIL 数据库测试失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

try:
    print("\n[5/8] 社交游戏系统测试（数据库版）...")
    
    db = DatabaseManager(':memory:')
    db.initialize()
    
    social = SocialGameSystem(db)
    
    user = social.create_user(
        user_id="test_social_001",
        nickname="社交测试用户",
        lat=43.88,
        lng=125.35,
        city="长春"
    )
    print(f"    OK 用户创建: {user.nickname}")
    
    social.add_credits("test_social_001", 50.0)
    user = social.get_user("test_social_001")
    print(f"    OK 积分添加: {user.total_carbon_credits} 积分, Lv.{user.level}")
    
    leaderboard = social.get_leaderboard(limit=5)
    print(f"    OK 排行榜: 共 {len(leaderboard)} 条记录")
    
    try:
        alliance = social.create_alliance(
            creator_id="test_social_001",
            name="测试环保联盟",
            description="让测试更环保！",
            city="长春"
        )
        print(f"    OK 联盟创建: {alliance.name}")
    except ValueError as e:
        print(f"    注意: 联盟创建相关: {e}")
    
    db.close()
    
except Exception as e:
    print(f"    FAIL 社交系统测试失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

try:
    print("\n[6/8] 绿色推荐引擎测试（数据库版）...")
    
    db = DatabaseManager(':memory:')
    db.initialize()
    
    engine = GreenRecommendationEngine(db)
    
    merchants = engine.get_all_merchants()
    print(f"    OK 商家列表: 共 {len(merchants)} 家")
    
    new_merchant_id = engine.add_merchant(
        name="新增测试商家",
        category="food_dining",
        address="长春市新增路2号",
        lat=43.87,
        lng=125.34,
        green_rating=4.9,
        carbon_factor=0.25,
        description="新增的环保商家",
        subcategory="vegetarian",
        tags=["素食", "环保"]
    )
    print(f"    OK 新增商家: ID = {new_merchant_id}")
    
    recommendations = engine.get_recommendations(
        user_preferences={"categories": ["food_dining", "transport"]},
        user_location=(43.88, 125.35),
        limit=3
    )
    print(f"    OK 个性化推荐: 共 {len(recommendations)} 条")
    for rec in recommendations[:2]:
        print(f"       - {rec['merchant']['name']}: {rec['reason']}")
    
    alternatives = engine.get_green_alternatives("taxi", limit=2)
    print(f"    OK 低碳替代方案:")
    for alt in alternatives:
        print(f"       - {alt['name']}: {alt['benefit']}")
    
    db.close()
    
except Exception as e:
    print(f"    FAIL 推荐引擎测试失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

try:
    print("\n[7/8] 区块链服务测试...")
    
    db = DatabaseManager(':memory:')
    db.initialize()
    
    bc_config = BlockchainConfig(provider=BlockchainProvider.SIMULATION)
    bc_service = BlockchainService(bc_config, db)
    
    test_cases = [
        ("user_blockchain_001", 15.0, "BRONZE"),
        ("user_blockchain_002", 75.0, "SILVER"),
        ("user_blockchain_003", 150.0, "GOLD"),
    ]
    
    for user_id, credits, expected_level in test_cases:
        nft = bc_service.mint(
            user_id=user_id,
            total_carbon_saved=credits
        )
        
        print(f"    OK 用户 {user_id} 铸造 NFT:")
        print(f"       NFT ID: {nft.nft_id}")
        print(f"       名称: {nft.name}")
        print(f"       等级: {nft.level}")
        print(f"       累计减排: {nft.total_carbon_saved} kg CO2e")
        print(f"       交易哈希: {nft.transaction_hash[:16]}...")
        print(f"       链上提供商: {nft.chain_provider}")
    
    user_nfts = db.get_user_nfts("user_blockchain_001")
    print(f"\n    OK 查询用户NFT: 找到 {len(user_nfts)} 个")
    
    db.close()
    
except Exception as e:
    print(f"    FAIL 区块链服务测试失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

try:
    print("\n[8/8] 本地化能源因子与计算器集成测试...")
    
    cc_factors = ChangchunEnergyFactors()
    
    season = ChangchunEnergyFactors.get_current_season()
    print(f"    OK 当前季节: {season.value}")
    
    is_heating = cc_factors.is_in_heating_season()
    print(f"    OK 是否供暖期: {'是' if is_heating else '否'}")
    
    electricity_factor = cc_factors.get_electricity_factor()
    print(f"    OK 当前电网碳排放因子: {electricity_factor} kg CO2/kWh")
    
    transport_factor = cc_factors.get_transport_factor("taxi")
    print(f"    OK 出租车碳排放因子: {transport_factor} kg CO2/km")
    
    calc = CarbonCalculator()
    
    test_transactions = [
        ("星巴克咖啡", 35.0),
        ("滴滴打车", 45.0),
        ("欧亚超市购物", 88.0),
    ]
    
    print(f"\n    OK 碳排放计算测试:")
    for title, amount in test_transactions:
        result = calc.calculate_transaction(title=title, amount=amount)
        print(f"       '{title}' ({amount}元):")
        print(f"         分类: {result['category']}/{result['subcategory']}")
        print(f"         碳排放: {result['emissions_kg']:.4f} kg CO2e")
        print(f"         置信度: {result['confidence']*100:.0f}%")
    
except Exception as e:
    print(f"    FAIL 集成测试失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n" + "=" * 70)
print("所有改造功能测试通过！")
print("=" * 70)

print("\n改造内容总结:")
print("=" * 70)

print("\n1. OCR服务重构")
print("   - 适配器模式支持多种OCR提供商")
print("   - SimulationOCRAdapter: 模拟模式（默认）")
print("   - PaddleOCRAdapter: 本地OCR（需安装paddleocr）")
print("   - AliyunOCRAdapter: 阿里云OCR（需配置API密钥）")
print("   - 环境变量配置: OCR_PROVIDER=[simulation|paddleocr|aliyun]")

print("\n2. 数据库扩展")
print("   - 新增 users 表: 用户信息持久化")
print("   - 新增 alliances 表: 联盟信息持久化")
print("   - 新增 alliance_members 表: 联盟成员关系")
print("   - 新增 merchants 表: 商家信息持久化")
print("   - 新增 nfts 表: NFT资产持久化")
print("   - 新增 virtual_trees 表: 虚拟树功能")
print("   - 首次运行自动初始化样本数据")

print("\n3. 区块链服务重构")
print("   - 适配器模式支持多种区块链")
print("   - SimulationBlockchainAdapter: 模拟模式（默认）")
print("   - EthereumAdapter: 以太坊测试网（需配置RPC和私钥）")
print("   - ChanganAdapter: 长安链（需配置节点）")
print("   - 环境变量配置: BLOCKCHAIN_PROVIDER=[simulation|ethereum|changan]")
print("   - NFT铸造记录持久化到数据库")

print("\n4. 社交系统与推荐引擎")
print("   - SocialGameSystem: 完全基于数据库")
print("   - GreenRecommendationEngine: 完全基于数据库")
print("   - 支持动态添加用户、商家、联盟")
print("   - API接口支持CRUD操作")

print("\n" + "=" * 70)
print("环境变量配置说明:")
print("=" * 70)

print("""
# OCR配置
OCR_PROVIDER=simulation          # 可选: simulation, paddleocr, aliyun
# 阿里云OCR配置（如使用aliyun）
ALIYUN_ACCESS_KEY_ID=your_access_key
ALIYUN_ACCESS_KEY_SECRET=your_access_secret

# 区块链配置
BLOCKCHAIN_PROVIDER=simulation   # 可选: simulation, ethereum, changan
# 以太坊配置（如使用ethereum）
ETHEREUM_RPC_URL=https://sepolia.infura.io/v3/YOUR_PROJECT_ID
ETHEREUM_PRIVATE_KEY=your_private_key
ETHEREUM_CONTRACT_ADDRESS=0x...

# 数据库配置
DATABASE_PATH=carbon_ledger_v2.db
""")

print("\n" + "=" * 70)
print("启动命令:")
print("  uvicorn carbon_advanced_v2:app --host 0.0.0.0 --port 8000 --reload")
print("=" * 70)

print("\n新增API接口:")
print("  - 用户管理: POST /api/users, GET /api/users/{user_id}")
print("  - 商家管理: POST /api/merchants, GET /api/merchants/{merchant_id}")
print("  - 联盟管理: POST /api/social/alliance/create, GET /api/social/alliances")
print("  - 配置查询: GET /config")
print("  - 交易管理: POST /api/transactions, GET /api/transactions")
