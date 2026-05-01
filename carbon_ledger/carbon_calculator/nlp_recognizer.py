from typing import Dict, List, Optional, Tuple
import re
from dataclasses import dataclass


@dataclass
class RecognizedCategory:
    """
    识别结果数据类
    """
    category: str
    subcategory: str
    confidence: float
    matched_keywords: List[str]
    quantity: float = 1.0
    quantity_unit: str = ''


class NLPRecognizer:
    """
    NLP文本识别器
    用于识别消费/行为类型，自动分类并提取数量信息
    """
    
    def __init__(self):
        """
        初始化NLP识别器
        """
        self.keyword_maps = self._build_keyword_maps()
        self.quantity_patterns = self._build_quantity_patterns()
    
    def _build_keyword_maps(self) -> Dict:
        """
        构建关键词映射表
        """
        return {
            'transport': {
                'taxi': ['出租车', '打车', '滴滴快车', '首汽约车', '神州专车', 't3出行', '高德打车'],
                'express': ['快车', '滴滴快车', '曹操专车', '顺风车', '拼车'],
                'subway': ['地铁', '轨道交通', '轻轨', 'metro'],
                'bus': ['公交', '巴士', '公交快线', 'BRT', '公共汽车'],
                'train': ['火车', '高铁', '动车', '城际', 'G字头', 'D字头', 'C字头'],
                'plane': ['飞机', '航班', '机票', '航空', '飞行', '波音', '空客'],
                'bike': ['共享单车', '单车', '自行车', '骑行', '摩拜', '哈啰', '美团单车'],
                'walk': ['步行', '走路', '徒步'],
                'private_car': ['私家车', '自驾', '开车', '油费', '停车费', '加油', '燃油费']
            },
            
            'shopping': {
                'clothing': ['服装', '衣服', '裤子', '鞋子', '包包', '服饰', '时装', '内衣', '外套', '童装'],
                'electronics': ['手机', '电脑', '平板', '耳机', '相机', '电视', '冰箱', '洗衣机', '空调', '家电', '数码'],
                'furniture': ['家具', '沙发', '床', '桌子', '椅子', '柜子', '家居', '装修', '建材'],
                'books': ['图书', '书籍', '教材', '杂志', '文具', '笔记本', '笔'],
                'other_shopping': ['超市', '购物', '商场', '便利店', '网购', '淘宝', '京东', '拼多多', '天猫']
            },
            
            'food': {
                'restaurant': ['餐饮', '餐厅', '饭店', '外卖', '美团外卖', '饿了么', '美食', '火锅', '烧烤', '炒菜', '快餐'],
                'grocery': ['超市', '生鲜', '菜市场', '买菜', '水果', '蔬菜', '肉类', '海鲜', '粮油'],
                'beef': ['牛肉', '牛排', '牛腩', '牛腱'],
                'pork': ['猪肉', '五花肉', '排骨', '肘子'],
                'chicken': ['鸡肉', '鸡翅', '鸡腿', '鸡胸肉'],
                'fish': ['鱼', '海鲜', '虾', '蟹', '贝类'],
                'vegetables': ['蔬菜', '青菜', '白菜', '萝卜', '番茄', '黄瓜'],
                'rice': ['大米', '米饭', '米面']
            },
            
            'home_energy': {
                'electricity': ['电费', '用电', '电力', '电表', '电量'],
                'natural_gas': ['燃气', '天然气', '煤气', '燃气费'],
                'heating': ['暖气', '供热', '供暖', '采暖费'],
                'water_heating': ['热水', '热水器', '洗澡']
            },
            
            'entertainment': {
                'movie': ['电影', '影院', '影城', '票房', '观影'],
                'gaming': ['游戏', '网游', '手游', '电竞', '充值', '点卡'],
                'travel_entertainment': ['旅游', '旅行', '酒店', '住宿', '景点', '门票', '度假']
            },
            
            'healthcare': {
                'hospital': ['医院', '看病', '挂号', '体检', '诊疗', '手术', '住院'],
                'pharmacy': ['药店', '药品', '买药', '处方', '保健品']
            },
            
            'education': {
                'tuition': ['学费', '培训费', '课程', '辅导班', '补习'],
                'books_stationery': ['书本', '文具', '教材', '作业本']
            }
        }
    
    def _build_quantity_patterns(self) -> List[Dict]:
        """
        构建数量提取模式
        """
        return [
            {
                'pattern': r'(\d+\.?\d*)\s*(公里|km|千米)',
                'unit': 'km',
                'multiplier': 1.0
            },
            {
                'pattern': r'(\d+\.?\d*)\s*(米|m)',
                'unit': 'km',
                'multiplier': 0.001
            },
            {
                'pattern': r'(\d+\.?\d*)\s*(度|kwh|千瓦时)',
                'unit': 'kwh',
                'multiplier': 1.0
            },
            {
                'pattern': r'(\d+\.?\d*)\s*(升|L|l)',
                'unit': 'L',
                'multiplier': 1.0
            },
            {
                'pattern': r'(\d+\.?\d*)\s*(公斤|kg|千克)',
                'unit': 'kg',
                'multiplier': 1.0
            },
            {
                'pattern': r'(\d+\.?\d*)\s*(斤)',
                'unit': 'kg',
                'multiplier': 0.5
            },
            {
                'pattern': r'(\d+\.?\d*)\s*(克|g)',
                'unit': 'kg',
                'multiplier': 0.001
            },
            {
                'pattern': r'(\d+\.?\d*)\s*(小时|h|hr)',
                'unit': 'hour',
                'multiplier': 1.0
            },
            {
                'pattern': r'(\d+\.?\d*)\s*(分钟|min)',
                'unit': 'hour',
                'multiplier': 1/60
            }
        ]
    
    def recognize(self, text: str, amount: float = None) -> RecognizedCategory:
        """
        识别文本，返回分类结果
        
        Args:
            text: 待识别的文本（如消费标题、描述）
            amount: 消费金额（用于基于金额的计算）
            
        Returns:
            RecognizedCategory: 识别结果
        """
        if not text:
            return RecognizedCategory(
                category='unknown',
                subcategory='unknown',
                confidence=0.0,
                matched_keywords=[],
                quantity=amount if amount else 1.0
            )
        
        text_lower = text.lower()
        
        best_match = None
        best_score = 0
        matched_keywords = []
        
        for category, subcategories in self.keyword_maps.items():
            for subcategory, keywords in subcategories.items():
                score = 0
                current_matched = []
                
                for keyword in keywords:
                    if keyword in text_lower:
                        score += 1
                        current_matched.append(keyword)
                
                if score > best_score:
                    best_score = score
                    best_match = (category, subcategory)
                    matched_keywords = current_matched
        
        quantity = self._extract_quantity(text_lower)
        
        if best_match:
            category, subcategory = best_match
            confidence = min(best_score * 0.2, 0.95)
            
            if category == 'shopping' and amount:
                quantity = amount / 1000
            elif category == 'food' and subcategory == 'restaurant' and amount:
                quantity = amount / 1000
            elif category == 'food' and subcategory == 'grocery' and amount:
                quantity = amount / 1000
            
            return RecognizedCategory(
                category=category,
                subcategory=subcategory,
                confidence=confidence,
                matched_keywords=matched_keywords,
                quantity=quantity['value'] if quantity['value'] > 0 else (amount if amount else 1.0),
                quantity_unit=quantity['unit']
            )
        
        if amount:
            return RecognizedCategory(
                category='shopping',
                subcategory='other_shopping',
                confidence=0.5,
                matched_keywords=[],
                quantity=amount / 1000
            )
        
        return RecognizedCategory(
            category='unknown',
            subcategory='unknown',
            confidence=0.0,
            matched_keywords=[]
        )
    
    def _extract_quantity(self, text: str) -> Dict:
        """
        从文本中提取数量信息
        """
        result = {
            'value': 0.0,
            'unit': ''
        }
        
        for pattern_info in self.quantity_patterns:
            matches = re.findall(pattern_info['pattern'], text, re.IGNORECASE)
            if matches:
                value = float(matches[0][0]) * pattern_info['multiplier']
                result['value'] = value
                result['unit'] = pattern_info['unit']
                break
        
        return result
    
    def recognize_transport(self, transport_type: str, distance_km: float) -> RecognizedCategory:
        """
        专门识别出行类型
        """
        type_mapping = {
            'taxi': ('transport', 'taxi', 0.95),
            'express': ('transport', 'express', 0.90),
            'subway': ('transport', 'subway', 0.95),
            'bus': ('transport', 'bus', 0.95),
            'train': ('transport', 'train', 0.95),
            'plane': ('transport', 'plane', 0.95),
            'bike': ('transport', 'bike', 0.90),
            'walk': ('transport', 'walk', 0.90)
        }
        
        if transport_type in type_mapping:
            category, subcategory, confidence = type_mapping[transport_type]
            return RecognizedCategory(
                category=category,
                subcategory=subcategory,
                confidence=confidence,
                matched_keywords=[transport_type],
                quantity=distance_km,
                quantity_unit='km'
            )
        
        return RecognizedCategory(
            category='transport',
            subcategory='taxi',
            confidence=0.5,
            matched_keywords=[],
            quantity=distance_km
        )
    
    def recognize_energy(self, device_type: str, energy_kwh: float) -> RecognizedCategory:
        """
        专门识别能源消耗类型
        """
        device_mapping = {
            'air_conditioner': ('home_energy', 'electricity', 0.90),
            'light': ('home_energy', 'electricity', 0.85),
            'refrigerator': ('home_energy', 'electricity', 0.90),
            'washing_machine': ('home_energy', 'electricity', 0.90),
            'water_heater': ('home_energy', 'water_heating', 0.90),
            'tv': ('home_energy', 'electricity', 0.85),
            'network': ('home_energy', 'electricity', 0.80)
        }
        
        if device_type in device_mapping:
            category, subcategory, confidence = device_mapping[device_type]
            return RecognizedCategory(
                category=category,
                subcategory=subcategory,
                confidence=confidence,
                matched_keywords=[device_type],
                quantity=energy_kwh,
                quantity_unit='kwh'
            )
        
        return RecognizedCategory(
            category='home_energy',
            subcategory='electricity',
            confidence=0.5,
            matched_keywords=[],
            quantity=energy_kwh
        )
    
    def batch_recognize(self, items: List[Dict], text_key: str = 'title', 
                        amount_key: str = 'amount') -> List[Tuple[Dict, RecognizedCategory]]:
        """
        批量识别
        """
        results = []
        for item in items:
            text = item.get(text_key, '')
            amount = item.get(amount_key)
            recognized = self.recognize(text, amount)
            results.append((item, recognized))
        return results
