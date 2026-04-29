import requests
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import json


class BaseFetcher(ABC):
    """
    数据抓取器基类
    Base Fetcher Class
    """
    
    def __init__(self, config: Dict[str, Any]):
        """
        初始化数据抓取器
        """
        self.config = config
        self.api_base_url = config.get('api_base_url', '')
        self.api_key = config.get('api_key', '')
        self.timeout = config.get('timeout', 30)
        self.session = requests.Session()
        self.session.headers.update({
            'Content-Type': 'application/json',
            'Authorization': f'Bearer {self.api_key}' if self.api_key else ''
        })
    
    @abstractmethod
    def fetch(self, start_date: datetime = None, end_date: datetime = None) -> List[Dict]:
        """
        抓取数据的抽象方法
        """
        pass
    
    def _make_request(self, method: str, endpoint: str, 
                      params: Dict = None, data: Dict = None) -> Optional[Dict]:
        """
        发起HTTP请求
        """
        url = f"{self.api_base_url}{endpoint}"
        try:
            if method.upper() == 'GET':
                response = self.session.get(url, params=params, timeout=self.timeout)
            elif method.upper() == 'POST':
                response = self.session.post(url, params=params, json=data, timeout=self.timeout)
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")
            
            response.raise_for_status()
            return response.json()
        except requests.exceptions.RequestException as e:
            print(f"Request error: {e}")
            return None
    
    def _get_date_range(self, start_date: datetime = None, end_date: datetime = None) -> tuple:
        """
        获取日期范围，默认为最近30天
        """
        if end_date is None:
            end_date = datetime.now()
        if start_date is None:
            start_date = end_date - timedelta(days=30)
        return start_date, end_date
    
    def _format_date(self, dt: datetime) -> str:
        """
        格式化日期为字符串
        """
        return dt.strftime('%Y-%m-%d %H:%M:%S')
    
    def close(self):
        """
        关闭会话
        """
        if self.session:
            self.session.close()
