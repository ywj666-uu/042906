from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
from collections import defaultdict


@dataclass
class DonationProject:
    """
    环保捐赠项目
    """
    id: str
    name: str
    description: str
    category: str
    location: str
    required_credits_min: float
    required_credits_max: float
    impact_description: str
    image_url: str
    organization: str
    is_active: bool
    total_donated_credits: float
    target_credits: float


class DonationManager:
    """
    捐赠管理器
    允许用户将碳额度捐赠给环保项目
    """
    
    def __init__(self, credit_manager: 'CarbonCreditManager' = None):
        """
        初始化捐赠管理器
        """
        self.credit_manager = credit_manager
        self.projects = self._load_default_projects()
        self.donation_history: List[Dict] = []
    
    def _load_default_projects(self) -> Dict[str, DonationProject]:
        """
        加载默认环保项目
        """
        projects = [
            DonationProject(
                id='project_001',
                name='内蒙古阿拉善治沙造林项目',
                description='在内蒙古阿拉善地区种植梭梭树，治理沙漠化，改善当地生态环境。每捐赠1吨碳额度，可种植约5棵梭梭树。',
                category='afforestation',
                location='内蒙古阿拉善',
                required_credits_min=0.1,
                required_credits_max=100.0,
                impact_description='每捐赠1吨碳额度，相当于种植5棵梭梭树，每年可吸收约100kg CO2',
                image_url='',
                organization='阿拉善SEE生态协会',
                is_active=True,
                total_donated_credits=15230.5,
                target_credits=50000.0
            ),
            DonationProject(
                id='project_002',
                name='云南西双版纳热带雨林保护',
                description='保护云南西双版纳热带雨林生态系统，支持当地社区开展可持续发展项目。',
                category='conservation',
                location='云南西双版纳',
                required_credits_min=0.1,
                required_credits_max=100.0,
                impact_description='您的捐赠将用于热带雨林保护，每1公顷热带雨林每年可吸收约25吨CO2',
                image_url='',
                organization='大自然保护协会(TNC)',
                is_active=True,
                total_donated_credits=8765.0,
                target_credits=30000.0
            ),
            DonationProject(
                id='project_003',
                name='四川大熊猫栖息地保护',
                description='支持四川大熊猫自然保护区的保护工作，包括栖息地恢复、监测和反盗猎等。',
                category='wildlife',
                location='四川卧龙',
                required_credits_min=0.5,
                required_credits_max=50.0,
                impact_description='您的捐赠将直接用于大熊猫栖息地保护，保护生物多样性的同时也保护了重要的碳汇',
                image_url='',
                organization='WWF世界自然基金会',
                is_active=True,
                total_donated_credits=12340.0,
                target_credits=25000.0
            ),
            DonationProject(
                id='project_004',
                name='青海三江源湿地保护',
                description='保护三江源国家公园的湿地生态系统，这是长江、黄河、澜沧江的源头地区。',
                category='wetland',
                location='青海三江源',
                required_credits_min=0.1,
                required_credits_max=100.0,
                impact_description='湿地是重要的碳汇，每公顷湿地的碳储存能力是森林的5-10倍',
                image_url='',
                organization='中国绿化基金会',
                is_active=True,
                total_donated_credits=6543.0,
                target_credits=20000.0
            ),
            DonationProject(
                id='project_005',
                name='浙江丽水竹林碳汇项目',
                description='在浙江丽水发展竹林碳汇项目，竹林具有高效的碳吸收能力。',
                category='afforestation',
                location='浙江丽水',
                required_credits_min=0.1,
                required_credits_max=50.0,
                impact_description='竹林的年碳吸收量是普通森林的2-3倍，每公顷竹林年吸收约20吨CO2',
                image_url='',
                organization='中国绿色碳汇基金会',
                is_active=True,
                total_donated_credits=9876.0,
                target_credits=40000.0
            ),
            DonationProject(
                id='project_006',
                name='海洋珊瑚礁修复项目',
                description='支持南海珊瑚礁生态系统修复，珊瑚礁不仅是生物多样性热点，也是重要的蓝碳生态系统。',
                category='marine',
                location='南海',
                required_credits_min=1.0,
                required_credits_max=100.0,
                impact_description='健康的珊瑚礁生态系统支持丰富的海洋生物多样性，也是重要的蓝碳碳汇',
                image_url='',
                organization='蓝碳联盟',
                is_active=True,
                total_donated_credits=4321.0,
                target_credits=15000.0
            ),
            DonationProject(
                id='project_007',
                name='清洁能源推广项目',
                description='在偏远农村地区推广太阳能、沼气等清洁能源，替代传统生物质燃料。',
                category='energy',
                location='全国农村地区',
                required_credits_min=0.1,
                required_credits_max=100.0,
                impact_description='每安装一套太阳能系统，每年可减少约2吨CO2排放，同时改善农户生活条件',
                image_url='',
                organization='阳光动力基金会',
                is_active=True,
                total_donated_credits=18765.0,
                target_credits=60000.0
            ),
            DonationProject(
                id='project_008',
                name='城市社区绿化项目',
                description='在城市社区开展屋顶绿化、垂直绿化等项目，增加城市碳汇，改善城市微气候。',
                category='urban',
                location='全国城市',
                required_credits_min=0.1,
                required_credits_max=50.0,
                impact_description='城市绿化不仅吸收CO2，还能降低城市热岛效应，改善空气质量',
                image_url='',
                organization='中国城市科学研究会',
                is_active=True,
                total_donated_credits=7654.0,
                target_credits=25000.0
            )
        ]
        
        return {p.id: p for p in projects}
    
    def get_available_projects(self, category: str = None) -> List[DonationProject]:
        """
        获取可用项目列表
        
        Args:
            category: 类别筛选
            
        Returns:
            项目列表
        """
        available = [p for p in self.projects.values() if p.is_active]
        
        if category:
            available = [p for p in available if p.category == category]
        
        return available
    
    def get_project_by_id(self, project_id: str) -> Optional[DonationProject]:
        """
        根据ID获取项目信息
        """
        return self.projects.get(project_id)
    
    def donate(self, project_id: str, amount: float, user_id: str = None) -> Dict:
        """
        捐赠碳额度
        
        Args:
            project_id: 项目ID
            amount: 捐赠数量（吨CO2e）
            user_id: 用户ID
            
        Returns:
            捐赠结果
        """
        project = self.get_project_by_id(project_id)
        
        if not project:
            return {
                'success': False,
                'message': f'未找到项目: {project_id}'
            }
        
        if not project.is_active:
            return {
                'success': False,
                'message': '该项目暂不接受捐赠'
            }
        
        if amount < project.required_credits_min:
            return {
                'success': False,
                'message': f'捐赠数量不足。最低捐赠: {project.required_credits_min} 吨'
            }
        
        if amount > project.required_credits_max:
            return {
                'success': False,
                'message': f'单次捐赠数量超限。最高捐赠: {project.required_credits_max} 吨'
            }
        
        if self.credit_manager:
            available_credits = self.credit_manager.get_available_credits()
            if available_credits < amount:
                return {
                    'success': False,
                    'message': f'碳额度不足。可用: {available_credits} 吨, 需要: {amount} 吨'
                }
            
            deduct_result = self.credit_manager.deduct_credits(
                amount=amount,
                reason=f'捐赠给项目: {project.name}'
            )
            
            if not deduct_result['success']:
                return {
                    'success': False,
                    'message': '额度扣除失败'
                }
        
        project.total_donated_credits += amount
        
        donation = {
            'id': f'DONATE_{datetime.now().strftime("%Y%m%d%H%M%S")}',
            'project_id': project_id,
            'project_name': project.name,
            'user_id': user_id,
            'amount': amount,
            'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'status': 'success',
            'certificate_id': self._generate_certificate_id()
        }
        
        self.donation_history.append(donation)
        
        return {
            'success': True,
            'message': f'成功捐赠 {amount} 吨碳额度给项目: {project.name}',
            'donation': donation,
            'project': {
                'id': project.id,
                'name': project.name,
                'description': project.description,
                'organization': project.organization,
                'impact_description': project.impact_description
            },
            'certificate': self._generate_certificate(donation, project)
        }
    
    def _generate_certificate_id(self) -> str:
        """
        生成捐赠证书ID
        """
        import random
        import string
        
        chars = string.ascii_uppercase + string.digits
        return 'CERT-' + ''.join(random.choice(chars) for _ in range(10))
    
    def _generate_certificate(self, donation: Dict, project: DonationProject) -> Dict:
        """
        生成捐赠证书
        """
        return {
            'certificate_id': donation['certificate_id'],
            'donor_name': '爱心人士',
            'project_name': project.name,
            'organization': project.organization,
            'donation_amount': donation['amount'],
            'donation_date': donation['timestamp'],
            'issue_date': datetime.now().strftime('%Y-%m-%d'),
            'impact_description': project.impact_description,
            'verification_url': f'https://verify.carbonledger.org/{donation["certificate_id"]}'
        }
    
    def get_donation_history(self, user_id: str = None, limit: int = 50) -> List[Dict]:
        """
        获取捐赠历史
        
        Args:
            user_id: 用户ID筛选
            limit: 返回记录数限制
            
        Returns:
            捐赠历史列表
        """
        history = self.donation_history
        
        if user_id:
            history = [h for h in history if h.get('user_id') == user_id]
        
        return history[-limit:][::-1]
    
    def get_project_categories(self) -> List[Dict]:
        """
        获取项目类别
        """
        categories = defaultdict(int)
        for project in self.projects.values():
            if project.is_active:
                categories[project.category] += 1
        
        category_names = {
            'afforestation': '植树造林',
            'conservation': '生态保护',
            'wildlife': '野生动物',
            'wetland': '湿地保护',
            'marine': '海洋保护',
            'energy': '清洁能源',
            'urban': '城市绿化'
        }
        
        return [
            {
                'category': cat,
                'name': category_names.get(cat, cat),
                'count': count
            }
            for cat, count in categories.items()
        ]
    
    def get_user_donation_summary(self, user_id: str) -> Dict:
        """
        获取用户捐赠摘要
        """
        user_history = [h for h in self.donation_history if h.get('user_id') == user_id]
        
        if not user_history:
            return {
                'user_id': user_id,
                'total_donations': 0,
                'total_amount': 0.0,
                'by_category': {},
                'by_project': {}
            }
        
        total_amount = sum(h.get('amount', 0) for h in user_history)
        
        by_category = defaultdict(lambda: {'count': 0, 'amount': 0.0})
        by_project = defaultdict(lambda: {'count': 0, 'amount': 0.0, 'name': ''})
        
        for h in user_history:
            project = self.get_project_by_id(h.get('project_id', ''))
            if project:
                by_category[project.category]['count'] += 1
                by_category[project.category]['amount'] += h.get('amount', 0)
                
                by_project[h.get('project_id')]['count'] += 1
                by_project[h.get('project_id')]['amount'] += h.get('amount', 0)
                by_project[h.get('project_id')]['name'] = project.name
        
        return {
            'user_id': user_id,
            'total_donations': len(user_history),
            'total_amount': round(total_amount, 4),
            'by_category': dict(by_category),
            'by_project': dict(by_project),
            'last_donation': user_history[-1] if user_history else None,
            'equivalent_impact': {
                'trees_planted': round(total_amount * 5, 0),
                'co2_absorbed_kg': round(total_amount * 1000, 0),
                'cars_off_road_days': round(total_amount / 0.21, 0)
            }
        }
    
    def get_project_statistics(self, project_id: str) -> Dict:
        """
        获取项目统计信息
        """
        project = self.get_project_by_id(project_id)
        
        if not project:
            return {
                'success': False,
                'message': '项目不存在'
            }
        
        progress_percent = (project.total_donated_credits / project.target_credits * 100) if project.target_credits > 0 else 0
        
        return {
            'success': True,
            'project_id': project.id,
            'project_name': project.name,
            'organization': project.organization,
            'total_donated': project.total_donated_credits,
            'target': project.target_credits,
            'progress_percent': round(progress_percent, 2),
            'remaining': round(project.target_credits - project.total_donated_credits, 4),
            'equivalent_impact': {
                'trees_planted': round(project.total_donated_credits * 5, 0),
                'co2_offset_ton': round(project.total_donated_credits, 2)
            }
        }
