from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass
from datetime import datetime

from .nlp_recognizer import NLPRecognizer, RecognizedCategory
from .carbon_factors import CarbonFactorLibrary, CarbonFactor


@dataclass
class CarbonEmissionResult:
    """
    碳排放计算结果
    """
    id: str
    source: str
    category: str
    subcategory: str
    emissions_kg: float
    emissions_kg_lower: float
    emissions_kg_upper: float
    factor: float
    factor_unit: str
    quantity: float
    quantity_unit: str
    confidence: float
    time: str
    original_data: Dict
    uncertainty: float


class CarbonCalculator:
    """
    碳排放计算器
    整合NLP识别和碳排放因子库，计算各类消费/行为的碳排放量
    """
    
    def __init__(self, custom_factors: Dict = None):
        """
        初始化碳排放计算器
        """
        self.recognizer = NLPRecognizer()
        self.factor_library = CarbonFactorLibrary(custom_factors)
    
    def calculate_transaction(self, transaction: Dict) -> CarbonEmissionResult:
        """
        计算单笔交易（支付宝/微信）的碳排放量
        """
        title = transaction.get('title', '')
        amount = transaction.get('amount', 0.0)
        created_time = transaction.get('created_time', '')
        transaction_id = transaction.get('transaction_id', '')
        source = transaction.get('source', 'unknown')
        
        recognized = self.recognizer.recognize(title, amount)
        
        if recognized.category == 'unknown':
            return CarbonEmissionResult(
                id=transaction_id,
                source=source,
                category='unknown',
                subcategory='unknown',
                emissions_kg=0.0,
                emissions_kg_lower=0.0,
                emissions_kg_upper=0.0,
                factor=0.0,
                factor_unit='kg CO2e',
                quantity=amount,
                quantity_unit='CNY',
                confidence=0.0,
                time=created_time,
                original_data=transaction,
                uncertainty=0.0
            )
        
        calc_result = self.factor_library.calculate_emissions(
            recognized.category,
            recognized.subcategory,
            recognized.quantity
        )
        
        return CarbonEmissionResult(
            id=transaction_id,
            source=source,
            category=recognized.category,
            subcategory=recognized.subcategory,
            emissions_kg=calc_result['emissions'],
            emissions_kg_lower=calc_result.get('lower_bound', calc_result['emissions']),
            emissions_kg_upper=calc_result.get('upper_bound', calc_result['emissions']),
            factor=calc_result['factor'],
            factor_unit=calc_result['unit'],
            quantity=recognized.quantity,
            quantity_unit=recognized.quantity_unit or calc_result['unit'],
            confidence=recognized.confidence,
            time=created_time,
            original_data=transaction,
            uncertainty=calc_result['uncertainty']
        )
    
    def calculate_travel(self, travel_record: Dict) -> CarbonEmissionResult:
        """
        计算出行记录的碳排放量
        """
        transport_type = travel_record.get('transport_type', 'taxi')
        distance_km = travel_record.get('distance_km', 0.0)
        start_time = travel_record.get('start_time', '')
        trip_id = travel_record.get('trip_id', '')
        source = travel_record.get('source', 'travel')
        
        recognized = self.recognizer.recognize_transport(transport_type, distance_km)
        
        calc_result = self.factor_library.calculate_emissions(
            recognized.category,
            recognized.subcategory,
            recognized.quantity
        )
        
        return CarbonEmissionResult(
            id=trip_id,
            source=source,
            category=recognized.category,
            subcategory=recognized.subcategory,
            emissions_kg=calc_result['emissions'],
            emissions_kg_lower=calc_result.get('lower_bound', calc_result['emissions']),
            emissions_kg_upper=calc_result.get('upper_bound', calc_result['emissions']),
            factor=calc_result['factor'],
            factor_unit=calc_result['unit'],
            quantity=recognized.quantity,
            quantity_unit=recognized.quantity_unit,
            confidence=recognized.confidence,
            time=start_time,
            original_data=travel_record,
            uncertainty=calc_result['uncertainty']
        )
    
    def calculate_energy(self, energy_record: Dict) -> CarbonEmissionResult:
        """
        计算智能家居能耗的碳排放量
        """
        device_type = energy_record.get('device_type', 'unknown')
        energy_kwh = energy_record.get('energy_consumption', 0.0)
        start_time = energy_record.get('start_time', '')
        device_id = energy_record.get('device_id', '')
        source = energy_record.get('source', 'smart_home')
        
        recognized = self.recognizer.recognize_energy(device_type, energy_kwh)
        
        calc_result = self.factor_library.calculate_emissions(
            recognized.category,
            recognized.subcategory,
            recognized.quantity
        )
        
        return CarbonEmissionResult(
            id=device_id,
            source=source,
            category=recognized.category,
            subcategory=recognized.subcategory,
            emissions_kg=calc_result['emissions'],
            emissions_kg_lower=calc_result.get('lower_bound', calc_result['emissions']),
            emissions_kg_upper=calc_result.get('upper_bound', calc_result['emissions']),
            factor=calc_result['factor'],
            factor_unit=calc_result['unit'],
            quantity=recognized.quantity,
            quantity_unit=recognized.quantity_unit,
            confidence=recognized.confidence,
            time=start_time,
            original_data=energy_record,
            uncertainty=calc_result['uncertainty']
        )
    
    def calculate_batch(self, items: List[Dict], item_type: str = 'transaction') -> List[CarbonEmissionResult]:
        """
        批量计算碳排放量
        
        Args:
            items: 数据列表
            item_type: 数据类型，可选 'transaction', 'travel', 'energy'
        """
        results = []
        
        for item in items:
            if item_type == 'transaction':
                result = self.calculate_transaction(item)
            elif item_type == 'travel':
                result = self.calculate_travel(item)
            elif item_type == 'energy':
                result = self.calculate_energy(item)
            else:
                result = self.calculate_transaction(item)
            
            results.append(result)
        
        return results
    
    def aggregate_results(self, results: List[CarbonEmissionResult]) -> Dict:
        """
        聚合计算结果
        """
        if not results:
            return {
                'total_emissions_kg': 0.0,
                'total_emissions_kg_lower': 0.0,
                'total_emissions_kg_upper': 0.0,
                'by_category': {},
                'by_source': {},
                'count': 0
            }
        
        total = 0.0
        total_lower = 0.0
        total_upper = 0.0
        by_category = {}
        by_source = {}
        
        for result in results:
            total += result.emissions_kg
            total_lower += result.emissions_kg_lower
            total_upper += result.emissions_kg_upper
            
            if result.category not in by_category:
                by_category[result.category] = {
                    'emissions_kg': 0.0,
                    'count': 0,
                    'subcategories': {}
                }
            by_category[result.category]['emissions_kg'] += result.emissions_kg
            by_category[result.category]['count'] += 1
            
            if result.subcategory not in by_category[result.category]['subcategories']:
                by_category[result.category]['subcategories'][result.subcategory] = 0.0
            by_category[result.category]['subcategories'][result.subcategory] += result.emissions_kg
            
            if result.source not in by_source:
                by_source[result.source] = {
                    'emissions_kg': 0.0,
                    'count': 0
                }
            by_source[result.source]['emissions_kg'] += result.emissions_kg
            by_source[result.source]['count'] += 1
        
        for cat_data in by_category.values():
            cat_data['percentage'] = (cat_data['emissions_kg'] / total * 100) if total > 0 else 0.0
        
        for src_data in by_source.values():
            src_data['percentage'] = (src_data['emissions_kg'] / total * 100) if total > 0 else 0.0
        
        return {
            'total_emissions_kg': round(total, 4),
            'total_emissions_kg_lower': round(total_lower, 4),
            'total_emissions_kg_upper': round(total_upper, 4),
            'total_emissions_ton': round(total / 1000, 4),
            'by_category': by_category,
            'by_source': by_source,
            'count': len(results)
        }
    
    def calculate_custom(self, text: str, quantity: float, 
                         category: str = None, subcategory: str = None) -> Dict:
        """
        自定义计算碳排放量
        
        Args:
            text: 描述文本
            quantity: 数量
            category: 可选，指定类别
            subcategory: 可选，指定子类别
        """
        if category and subcategory:
            calc_result = self.factor_library.calculate_emissions(
                category, subcategory, quantity
            )
            return {
                'emissions_kg': calc_result['emissions'],
                'factor': calc_result['factor'],
                'unit': calc_result['unit'],
                'description': calc_result.get('description', ''),
                'source': calc_result.get('source', ''),
                'uncertainty': calc_result['uncertainty']
            }
        
        recognized = self.recognizer.recognize(text)
        
        if recognized.category == 'unknown':
            return {
                'emissions_kg': 0.0,
                'message': '无法识别的类别'
            }
        
        calc_result = self.factor_library.calculate_emissions(
            recognized.category,
            recognized.subcategory,
            quantity if quantity > 0 else recognized.quantity
        )
        
        return {
            'emissions_kg': calc_result['emissions'],
            'category': recognized.category,
            'subcategory': recognized.subcategory,
            'factor': calc_result['factor'],
            'unit': calc_result['unit'],
            'confidence': recognized.confidence,
            'description': calc_result.get('description', ''),
            'source': calc_result.get('source', ''),
            'uncertainty': calc_result['uncertainty']
        }
    
    def get_emission_factors(self) -> Dict:
        """
        获取所有碳排放因子
        """
        return self.factor_library.get_all_factors()
