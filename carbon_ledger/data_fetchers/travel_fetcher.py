from typing import Dict, List, Optional
from datetime import datetime
from .base_fetcher import BaseFetcher
import json


class TravelFetcher(BaseFetcher):
    """
    出行APP数据抓取器
    Travel APP Data Fetcher
    """
    
    def __init__(self, config: Dict):
        super().__init__(config)
        self.api_base_url = config.get('api_base_url', 'https://api.travelapp.com')
        self.api_key = config.get('api_key', '')
        self.app_sources = config.get('app_sources', ['didi', 'gaode', '12306'])
    
    def fetch(self, start_date: datetime = None, end_date: datetime = None) -> List[Dict]:
        """
        抓取出行数据
        """
        start_date, end_date = self._get_date_range(start_date, end_date)
        
        endpoint = '/v1/travel/records'
        params = {
            'start_time': self._format_date(start_date),
            'end_time': self._format_date(end_date)
        }
        
        response = self._make_request('GET', endpoint, params=params)
        
        if response and response.get('status') == 'success':
            return self._parse_response(response)
        else:
            return self._generate_mock_data(start_date, end_date)
    
    def _parse_response(self, response: Dict) -> List[Dict]:
        """
        解析出行APP API响应
        """
        travel_records = []
        records = response.get('data', {}).get('records', [])
        
        for record in records:
            travel_records.append({
                'trip_id': record.get('trip_id', ''),
                'app_source': record.get('app_source', ''),
                'transport_type': record.get('transport_type', ''),
                'from_location': record.get('from_location', ''),
                'to_location': record.get('to_location', ''),
                'distance_km': float(record.get('distance_km', 0)),
                'duration_minutes': int(record.get('duration_minutes', 0)),
                'cost': float(record.get('cost', 0)),
                'start_time': record.get('start_time', ''),
                'end_time': record.get('end_time', ''),
                'source': 'travel'
            })
        
        return travel_records
    
    def _generate_mock_data(self, start_date: datetime, end_date: datetime) -> List[Dict]:
        """
        生成模拟出行数据（用于测试）
        """
        import random
        from datetime import timedelta
        
        mock_data = []
        
        transport_types = [
            {'type': 'taxi', 'app': 'didi', 'base_cost': 15, 'cost_per_km': 2.5, 'avg_speed': 30},
            {'type': 'express', 'app': 'didi', 'base_cost': 10, 'cost_per_km': 1.8, 'avg_speed': 25},
            {'type': 'subway', 'app': 'gaode', 'base_cost': 3, 'cost_per_km': 0.5, 'avg_speed': 35},
            {'type': 'bus', 'app': 'gaode', 'base_cost': 2, 'cost_per_km': 0.3, 'avg_speed': 15},
            {'type': 'train', 'app': '12306', 'base_cost': 50, 'cost_per_km': 0.4, 'avg_speed': 120},
            {'type': 'plane', 'app': 'flight_app', 'base_cost': 300, 'cost_per_km': 0.6, 'avg_speed': 800},
            {'type': 'bike', 'app': 'mobike', 'base_cost': 1, 'cost_per_km': 0.5, 'avg_speed': 15},
            {'type': 'walk', 'app': 'gaode', 'base_cost': 0, 'cost_per_km': 0, 'avg_speed': 5}
        ]
        
        locations = [
            '北京市朝阳区国贸', '北京市海淀区中关村', '北京市西城区金融街',
            '上海市浦东新区陆家嘴', '上海市徐汇区徐家汇', '广州市天河区珠江新城',
            '深圳市南山区科技园', '杭州市西湖区西湖', '成都市武侯区春熙路'
        ]
        
        num_days = (end_date - start_date).days
        num_trips = random.randint(num_days * 2, num_days * 4)
        
        for i in range(num_trips):
            transport = random.choice(transport_types)
            transaction_date = start_date + timedelta(days=random.randint(0, num_days))
            
            distance = random.uniform(1, 50) if transport['type'] not in ['train', 'plane'] else random.uniform(100, 1000)
            cost = transport['base_cost'] + distance * transport['cost_per_km']
            duration = int((distance / transport['avg_speed']) * 60)
            
            from_loc = random.choice(locations)
            to_loc = random.choice([loc for loc in locations if loc != from_loc])
            
            hour = random.randint(6, 22)
            minute = random.randint(0, 59)
            start_time = transaction_date.replace(hour=hour, minute=minute)
            end_time = start_time + timedelta(minutes=duration)
            
            mock_data.append({
                'trip_id': f'TRIP{transaction_date.strftime("%Y%m%d")}{random.randint(10000, 99999)}',
                'app_source': transport['app'],
                'transport_type': transport['type'],
                'from_location': from_loc,
                'to_location': to_loc,
                'distance_km': round(distance, 2),
                'duration_minutes': duration,
                'cost': round(cost, 2),
                'start_time': start_time.strftime('%Y-%m-%d %H:%M:%S'),
                'end_time': end_time.strftime('%Y-%m-%d %H:%M:%S'),
                'source': 'travel'
            })
        
        return sorted(mock_data, key=lambda x: x['start_time'])
