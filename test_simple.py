#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
验证简化版碳账本系统
"""

import sys
import os
import io

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 60)
print("验证数字孪生个人碳账本 - 简化版")
print("=" * 60)

try:
    from carbon_app import CarbonCalculator, DatabaseManager
    print("\n[1/3] 模块导入测试...")
    print("    OK 成功导入 CarbonCalculator")
    print("    OK 成功导入 DatabaseManager")
except Exception as e:
    print(f"    FAIL 导入失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

try:
    print("\n[2/3] 碳排放计算器测试...")
    calc = CarbonCalculator()
    
    test_cases = [
        ("星巴克咖啡", 35.0),
        ("滴滴打车", 45.0),
        ("超市购物蔬菜水果", 88.0),
        ("电费缴费", 120.0),
    ]
    
    for title, amount in test_cases:
        record = calc.calculate_transaction(title, amount)
        print(f"    「{title}」")
        print(f"       分类: {record.category} / {record.subcategory}")
        print(f"       碳排放: {record.emissions_kg:.4f} kg CO2e (置信度: {record.confidence*100:.0f}%)")
    
    print("\n    出行测试:")
    travel = calc.calculate_travel("地铁", 15.5)
    print(f"    「地铁出行 15.5km」")
    print(f"       碳排放: {travel.emissions_kg:.4f} kg CO2e")
    
    print("\n    能源测试:")
    energy = calc.calculate_energy("电", 10.0)
    print(f"    「电力消耗 10kWh」")
    print(f"       碳排放: {energy.emissions_kg:.4f} kg CO2e")
    
except Exception as e:
    print(f"    FAIL 计算器测试失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

try:
    print("\n[3/3] 数据库测试...")
    db = DatabaseManager(':memory:')
    
    record = calc.calculate_transaction("测试消费", 100.0)
    record_id = db.add_transaction(record)
    print(f"    OK 成功添加记录 ID: {record_id}")
    
    stats = db.get_statistics()
    print(f"    OK 统计数据: 总记录 {stats['total_transactions']} 条")
    print(f"       总碳排放: {stats['total_emissions_kg']} kg CO2e")
    
    transactions = db.get_transactions()
    print(f"    OK 成功查询 {len(transactions)} 条记录")
    
except Exception as e:
    print(f"    FAIL 数据库测试失败: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

print("\n" + "=" * 60)
print("所有测试通过！")
print("=" * 60)
print("\n启动命令:")
print("  python carbon_app.py")
print("\n访问地址:")
print("  - Web界面: http://localhost:8000/web/")
print("  - API文档: http://localhost:8000/docs")
