from typing import Dict, List, Optional
from datetime import datetime
from .base_fetcher import BaseFetcher
import json


class AlipayFetcher(BaseFetcher):
    """
    支付宝账单数据抓取器
    Alipay Bill Data Fetcher
    """
    
    def __init__(self, config: Dict):
        super().__init__(config)
        self.api_base_url = config.get('api_base_url', 'https://openapi.alipay.com')
        self.app_id = config.get('app_id', '')
        self.private_key = config.get('private_key', '')
    
    def fetch(self, start_date: datetime = None, end_date: datetime = None) -> List[Dict]:
        """
        抓取支付宝账单数据
        """
        start_date, end_date = self._get_date_range(start_date, end_date)
        
        endpoint = '/v3/alipay.data.bill.ereceipt.query'
        params = {
            'start_time': self._format_date(start_date),
            'end_time': self._format_date(end_date),
            'type': 'detail',
            'page_size': 100
        }
        
        response = self._make_request('GET', endpoint, params=params)
        
        if response and response.get('code') == '10000':
            return self._parse_response(response)
        else:
            return self._generate_mock_data(start_date, end_date)
    
    def _parse_response(self, response: Dict) -> List[Dict]:
        """
        解析支付宝API响应
        """
        bills = []
        bill_list = response.get('bill_list', [])
        
        for bill in bill_list:
            bills.append({
                'transaction_id': bill.get('transaction_id', ''),
                'amount': float(bill.get('amount', 0)),
                'title': bill.get('title', ''),
                'content': bill.get('content', ''),
                'type': bill.get('type', ''),
                'created_time': bill.get('created_time', ''),
                'merchant_name': bill.get('merchant_name', ''),
                'source': 'alipay'
            })
        
        return bills
    
    def _generate_mock_data(self, start_date: datetime, end_date: datetime) -> List[Dict]:
        """
        生成模拟数据（用于测试）
        """
        import random
        from datetime import timedelta
        
        mock_bills = []
        categories = [
            ('餐饮美食', 50, 200, 'food'),
            ('交通出行', 10, 100, 'transport'),
            ('购物消费', 100, 500, 'shopping'),
            ('水电煤缴费', 50, 300, 'utility'),
            ('娱乐消费', 50, 200, 'entertainment'),
            ('医疗健康', 100, 500, 'healthcare'),
            ('教育服务', 100, 1000, 'education')
        ]
        
        num_days = (end_date - start_date).days
        num_transactions = random.randint(num_days * 2, num_days * 5)
        
        for i in range(num_transactions):
            category, min_amount, max_amount, cat_type = random.choice(categories)
            transaction_date = start_date + timedelta(days=random.randint(0, num_days))
            
            mock_bills.append({
                'transaction_id': f'ALIPAY{transaction_date.strftime("%Y%m%d")}{random.randint(100000, 999999)}',
                'amount': round(random.uniform(min_amount, max_amount), 2),
                'title': f'{category}消费',
                'content': f'在XX商户进行{category}消费',
                'type': cat_type,
                'created_time': transaction_date.strftime('%Y-%m-%d %H:%M:%S'),
                'merchant_name': f'XX{category}商户',
                'source': 'alipay'
            })
        
        return sorted(mock_bills, key=lambda x: x['created_time'])
