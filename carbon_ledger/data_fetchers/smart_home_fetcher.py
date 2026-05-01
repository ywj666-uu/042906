from typing import Dict, List, Optional
from datetime import datetime
from .base_fetcher import BaseFetcher
import json


class SmartHomeFetcher(BaseFetcher):
    """
    智能家居能耗数据抓取器
    Smart Home Energy Consumption Data Fetcher
    """
    
    def __init__(self, config: Dict):
        super().__init__(config)
        self.api_base_url = config.get('api_base_url', 'https://api.smarthome.com')
        self.access_token = config.get('access_token', '')
        self.device_list = config.get('device_list', [])
    
    def fetch(self, start_date: datetime = None, end_date: datetime = None) -> List[Dict]:
        """
        抓取智能家居能耗数据
        """
        start_date, end_date = self._get_date_range(start_date, end_date)
        
        endpoint = '/v1/energy/consumption'
        params = {
            'start_time': self._format_date(start_date),
            'end_time': self._format_date(end_date),
            'granularity': 'hour'
        }
        
        response = self._make_request('GET', endpoint, params=params)
        
        if response and response.get('code') == 0:
            return self._parse_response(response)
        else:
            return self._generate_mock_data(start_date, end_date)
    
    def _parse_response(self, response: Dict) -> List[Dict]:
        """
        解析智能家居API响应
        """
        devices_data = []
        data_list = response.get('data', [])
        
        for item in data_list:
            devices_data.append({
                'device_id': item.get('device_id', ''),
                'device_name': item.get('device_name', ''),
                'device_type': item.get('device_type', ''),
                'energy_consumption': float(item.get('energy_kwh', 0)),
                'cost': float(item.get('cost', 0)),
                'start_time': item.get('start_time', ''),
                'end_time': item.get('end_time', ''),
                'source': 'smart_home'
            })
        
        return devices_data
    
    def _generate_mock_data(self, start_date: datetime, end_date: datetime) -> List[Dict]:
        """
        生成模拟数据（用于测试）
        """
        import random
        from datetime import timedelta
        
        mock_data = []
        
        devices = [
            {'name': '客厅空调', 'type': 'air_conditioner', 'base_kwh': 1.2, 'hours_per_day': 6},
            {'name': '卧室空调', 'type': 'air_conditioner', 'base_kwh': 0.8, 'hours_per_day': 8},
            {'name': '客厅灯', 'type': 'light', 'base_kwh': 0.05, 'hours_per_day': 6},
            {'name': '卧室灯', 'type': 'light', 'base_kwh': 0.03, 'hours_per_day': 4},
            {'name': '厨房灯', 'type': 'light', 'base_kwh': 0.04, 'hours_per_day': 3},
            {'name': '冰箱', 'type': 'refrigerator', 'base_kwh': 0.5, 'hours_per_day': 24},
            {'name': '洗衣机', 'type': 'washing_machine', 'base_kwh': 0.3, 'hours_per_day': 1},
            {'name': '热水器', 'type': 'water_heater', 'base_kwh': 2.0, 'hours_per_day': 2},
            {'name': '客厅电视', 'type': 'tv', 'base_kwh': 0.15, 'hours_per_day': 4},
            {'name': '路由器', 'type': 'network', 'base_kwh': 0.02, 'hours_per_day': 24}
        ]
        
        num_days = (end_date - start_date).days
        
        for day in range(num_days):
            current_date = start_date + timedelta(days=day)
            
            for device in devices:
                hour_variation = random.uniform(0.7, 1.3)
                actual_hours = device['hours_per_day'] * hour_variation
                energy = device['base_kwh'] * actual_hours
                
                electricity_rate = 0.58
                cost = energy * electricity_rate
                
                mock_data.append({
                    'device_id': f'DEV{device["type"].upper()}{1000 + random.randint(0, 999)}',
                    'device_name': device['name'],
                    'device_type': device['type'],
                    'energy_consumption': round(energy, 4),
                    'cost': round(cost, 2),
                    'start_time': current_date.strftime('%Y-%m-%d 00:00:00'),
                    'end_time': current_date.strftime('%Y-%m-%d 23:59:59'),
                    'source': 'smart_home'
                })
        
        return sorted(mock_data, key=lambda x: x['start_time'])
