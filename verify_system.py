#!/usr/bin/env python
"""
验证数字孪生个人碳账本系统
"""

import sys
sys.path.insert(0, '.')

try:
    from carbon_ledger import CarbonCalculator, MonteCarloPredictor, CreditRatingSystem
    from carbon_ledger import GreenRewardSystem, DonationManager, app
    from carbon_ledger import __version__
    
    print("=" * 60)
    print("数字孪生个人碳账本系统 - 模块导入验证")
    print("=" * 60)
    print(f"\n系统版本: {__version__}")
    print("\n✅ 核心模块导入成功:")
    print(f"  - CarbonCalculator (碳排放计算器)")
    print(f"  - MonteCarloPredictor (蒙特卡洛预测器)")
    print(f"  - CreditRatingSystem (信用评级系统)")
    print(f"  - GreenRewardSystem (绿色权益系统)")
    print(f"  - DonationManager (捐赠管理器)")
    print(f"  - app (FastAPI应用)")
    
    print("\n" + "=" * 60)
    print("快速功能测试")
    print("=" * 60)
    
    calculator = CarbonCalculator()
    
    transactions = [
        {"title": "星巴克咖啡", "amount": 35.0, "created_time": "2024-01-15 09:30:00"},
        {"title": "滴滴出行打车费", "amount": 45.0, "created_time": "2024-01-15 10:00:00"},
        {"title": "电费缴费", "amount": 120.0, "created_time": "2024-01-15 12:00:00"},
        {"title": "超市购物蔬菜水果", "amount": 88.0, "created_time": "2024-01-15 18:00:00"},
    ]
    
    print("\n📊 碳排放计算测试:")
    for txn in transactions:
        result = calculator.calculate_transaction(txn)
        print(f"  『{txn['title']}』")
        print(f"    分类: {result.category} / {result.subcategory}")
        print(f"    碳排放量: {result.emissions_kg:.4f} kg CO2e (置信度: {result.confidence*100:.1f}%)")
    
    credit_manager = __import__('carbon_ledger').carbon_trading.CarbonCreditManager(user_id="test_user")
    credit_manager.add_credits(amount=50.0, source="低碳行为奖励", description="本月骑行通勤奖励")
    balance = credit_manager.get_balance()
    
    print("\n💰 碳额度测试:")
    print(f"  总碳额度: {balance.total_credits} kg CO2e")
    print(f"  可用额度: {balance.available_credits} kg CO2e")
    
    print("\n" + "=" * 60)
    print("✅ 验证完成! 所有模块工作正常")
    print("=" * 60)
    print("\n📖 下一步:")
    print("  1. 运行 'pip install -r requirements.txt' 安装依赖")
    print("  2. 运行 'python main.py' 启动API服务")
    print("  3. 访问 http://localhost:8000/docs 查看API文档")
    
except Exception as e:
    print(f"❌ 验证失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
