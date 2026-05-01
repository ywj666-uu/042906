from fastapi import FastAPI, HTTPException, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Dict, List, Optional
from datetime import datetime, date

from ..carbon_calculator import CarbonCalculator
from ..prediction import MonteCarloPredictor, TrendAnalyzer
from ..credit_rating import CreditRatingSystem
from ..carbon_trading import (
    CarbonCreditManager, GreenRewardSystem, DonationManager, CarbonTradingClient
)


app = FastAPI(
    title="数字孪生个人碳账本 API",
    description="通过API接口自动抓取用户消费数据，计算碳排放量，预测碳足迹趋势，生成低碳信用评级",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


calculator = CarbonCalculator()
predictor = MonteCarloPredictor(num_simulations=5000)
trend_analyzer = TrendAnalyzer()
rating_system = CreditRatingSystem()
credit_manager = CarbonCreditManager(user_id="default")
reward_system = GreenRewardSystem(credit_manager=credit_manager)
donation_manager = DonationManager(credit_manager=credit_manager)


class TransactionItem(BaseModel):
    transaction_id: Optional[str] = None
    title: str
    amount: float
    created_time: Optional[str] = None
    source: Optional[str] = "unknown"


class TravelItem(BaseModel):
    trip_id: Optional[str] = None
    transport_type: str
    distance_km: float
    duration_minutes: Optional[int] = None
    start_time: Optional[str] = None


class EnergyItem(BaseModel):
    device_id: Optional[str] = None
    device_type: str
    energy_consumption: float
    start_time: Optional[str] = None


class PredictionRequest(BaseModel):
    emission_records: List[Dict]
    forecast_days: int = 30


class RewardRequest(BaseModel):
    reward_id: str
    user_id: Optional[str] = None


class DonationRequest(BaseModel):
    project_id: str
    amount: float
    user_id: Optional[str] = None


@app.get("/")
async def root():
    return {
        "name": "数字孪生个人碳账本",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "carbon_calculator": "/api/carbon",
            "prediction": "/api/prediction",
            "rating": "/api/rating",
            "trading": "/api/trading"
        }
    }


@app.get("/api/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}


@app.post("/api/carbon/calculate/transaction")
async def calculate_transaction_emissions(item: TransactionItem):
    """
    计算单笔交易的碳排放量
    """
    transaction = {
        "transaction_id": item.transaction_id or f"TXN_{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "title": item.title,
        "amount": item.amount,
        "created_time": item.created_time or datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "source": item.source
    }
    
    result = calculator.calculate_transaction(transaction)
    
    return {
        "success": True,
        "data": {
            "id": result.id,
            "category": result.category,
            "subcategory": result.subcategory,
            "emissions_kg": result.emissions_kg,
            "emissions_kg_lower": result.emissions_kg_lower,
            "emissions_kg_upper": result.emissions_kg_upper,
            "factor": result.factor,
            "factor_unit": result.factor_unit,
            "quantity": result.quantity,
            "quantity_unit": result.quantity_unit,
            "confidence": result.confidence,
            "uncertainty": result.uncertainty
        }
    }


@app.post("/api/carbon/calculate/travel")
async def calculate_travel_emissions(item: TravelItem):
    """
    计算出行的碳排放量
    """
    travel = {
        "trip_id": item.trip_id or f"TRIP_{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "transport_type": item.transport_type,
        "distance_km": item.distance_km,
        "duration_minutes": item.duration_minutes,
        "start_time": item.start_time or datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "source": "travel"
    }
    
    result = calculator.calculate_travel(travel)
    
    return {
        "success": True,
        "data": {
            "id": result.id,
            "category": result.category,
            "subcategory": result.subcategory,
            "emissions_kg": result.emissions_kg,
            "factor": result.factor,
            "factor_unit": result.factor_unit,
            "quantity": result.quantity,
            "quantity_unit": result.quantity_unit,
            "confidence": result.confidence
        }
    }


@app.post("/api/carbon/calculate/energy")
async def calculate_energy_emissions(item: EnergyItem):
    """
    计算能源消耗的碳排放量
    """
    energy = {
        "device_id": item.device_id or f"DEV_{datetime.now().strftime('%Y%m%d%H%M%S')}",
        "device_type": item.device_type,
        "energy_consumption": item.energy_consumption,
        "start_time": item.start_time or datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        "source": "smart_home"
    }
    
    result = calculator.calculate_energy(energy)
    
    return {
        "success": True,
        "data": {
            "id": result.id,
            "category": result.category,
            "subcategory": result.subcategory,
            "emissions_kg": result.emissions_kg,
            "factor": result.factor,
            "factor_unit": result.factor_unit,
            "quantity": result.quantity,
            "quantity_unit": result.quantity_unit,
            "confidence": result.confidence
        }
    }


@app.post("/api/carbon/batch")
async def batch_calculate(
    transactions: List[TransactionItem] = Body(...),
    travels: List[TravelItem] = Body(default=[]),
    energy_items: List[EnergyItem] = Body(default=[])
):
    """
    批量计算碳排放量
    """
    all_results = []
    
    for item in transactions:
        transaction = {
            "transaction_id": item.transaction_id or f"TXN_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "title": item.title,
            "amount": item.amount,
            "created_time": item.created_time or datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "source": item.source
        }
        result = calculator.calculate_transaction(transaction)
        all_results.append({
            "type": "transaction",
            "data": {
                "id": result.id,
                "category": result.category,
                "subcategory": result.subcategory,
                "emissions_kg": result.emissions_kg
            }
        })
    
    for item in travels:
        travel = {
            "trip_id": item.trip_id or f"TRIP_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "transport_type": item.transport_type,
            "distance_km": item.distance_km,
            "duration_minutes": item.duration_minutes,
            "start_time": item.start_time or datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "source": "travel"
        }
        result = calculator.calculate_travel(travel)
        all_results.append({
            "type": "travel",
            "data": {
                "id": result.id,
                "category": result.category,
                "subcategory": result.subcategory,
                "emissions_kg": result.emissions_kg
            }
        })
    
    for item in energy_items:
        energy = {
            "device_id": item.device_id or f"DEV_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            "device_type": item.device_type,
            "energy_consumption": item.energy_consumption,
            "start_time": item.start_time or datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "source": "smart_home"
        }
        result = calculator.calculate_energy(energy)
        all_results.append({
            "type": "energy",
            "data": {
                "id": result.id,
                "category": result.category,
                "subcategory": result.subcategory,
                "emissions_kg": result.emissions_kg
            }
        })
    
    all_results_list = [r['data']['emissions_kg'] for r in all_results]
    total_emissions = sum(all_results_list) if all_results_list else 0
    
    return {
        "success": True,
        "count": len(all_results),
        "total_emissions_kg": round(total_emissions, 4),
        "results": all_results
    }


@app.post("/api/prediction/forecast")
async def predict_emissions(request: PredictionRequest):
    """
    蒙特卡洛模拟预测未来碳足迹
    """
    prediction = predictor.predict(
        emission_records=request.emission_records,
        forecast_days=request.forecast_days
    )
    
    return {
        "success": True,
        "data": {
            "period_days": prediction.period_days,
            "mean_emissions_kg": prediction.mean_emissions_kg,
            "median_emissions_kg": prediction.median_emissions_kg,
            "std_emissions_kg": prediction.std_emissions_kg,
            "min_emissions_kg": prediction.min_emissions_kg,
            "max_emissions_kg": prediction.max_emissions_kg,
            "percentile_5": prediction.percentile_5,
            "percentile_25": prediction.percentile_25,
            "percentile_75": prediction.percentile_75,
            "percentile_95": prediction.percentile_95,
            "daily_predictions": prediction.daily_predictions,
            "category_predictions": prediction.category_predictions,
            "num_simulations": prediction.num_simulations,
            "simulation_date": prediction.simulation_date
        }
    }


@app.post("/api/prediction/scenarios")
async def predict_scenarios(request: PredictionRequest):
    """
    多情景预测
    """
    scenarios = predictor.predict_with_scenarios(
        emission_records=request.emission_records,
        forecast_days=request.forecast_days
    )
    
    return {
        "success": True,
        "data": scenarios
    }


@app.post("/api/trend/analyze")
async def analyze_trend(emission_records: List[Dict]):
    """
    分析碳排放趋势
    """
    result = trend_analyzer.analyze(emission_records)
    
    return {
        "success": True,
        "data": {
            "overall_trend": result.overall_trend,
            "trend_direction": result.trend_direction,
            "trend_strength": result.trend_strength,
            "average_daily_emissions": result.average_daily_emissions,
            "emissions_change_percent": result.emissions_change_percent,
            "best_category": result.best_category,
            "worst_category": result.worst_category,
            "recommendations": result.recommendations,
            "analysis_date": result.analysis_date
        }
    }


@app.post("/api/rating/calculate")
async def calculate_rating(
    emission_records: List[Dict] = Body(...),
    low_carbon_actions: List[Dict] = Body(default=[]),
    user_profile: Dict = Body(default={})
):
    """
    计算低碳信用评级
    """
    rating = rating_system.calculate_rating(
        emission_records=emission_records,
        low_carbon_actions=low_carbon_actions,
        user_profile=user_profile
    )
    
    return {
        "success": True,
        "data": {
            "credit_score": rating.credit_score,
            "credit_rating": rating.credit_rating,
            "rating_description": rating.rating_description,
            "score_breakdown": rating.score_breakdown,
            "strengths": rating.strengths,
            "areas_for_improvement": rating.areas_for_improvement,
            "recommendations": rating.recommendations,
            "rating_date": rating.rating_date,
            "benchmark": {
                "avg_score": rating.benchmark_avg_score,
                "avg_rating": rating.benchmark_avg_rating,
                "percentile": rating.percentile
            },
            "impact": {
                "carbon_savings_potential_kg": rating.carbon_savings_potential_kg,
                "equivalent_trees": rating.equivalent_trees,
                "equivalent_car_km": rating.equivalent_car_km
            }
        }
    }


@app.get("/api/trading/credits")
async def get_credit_balance():
    """
    获取碳额度余额
    """
    balance = credit_manager.get_balance()
    
    return {
        "success": True,
        "data": {
            "total_credits": balance.total_credits,
            "available_credits": balance.available_credits,
            "pending_credits": balance.pending_credits,
            "locked_credits": balance.locked_credits,
            "last_updated": balance.last_updated
        }
    }


@app.get("/api/trading/rewards")
async def get_available_rewards(category: Optional[str] = None):
    """
    获取可兑换权益列表
    """
    rewards = reward_system.get_available_rewards(category=category)
    
    return {
        "success": True,
        "count": len(rewards),
        "data": [
            {
                "id": r.id,
                "name": r.name,
                "description": r.description,
                "category": r.category,
                "required_credits": r.required_credits,
                "actual_value": r.actual_value,
                "stock": r.stock,
                "terms": r.terms
            }
            for r in rewards
        ]
    }


@app.post("/api/trading/rewards/redeem")
async def redeem_reward(request: RewardRequest):
    """
    兑换权益
    """
    result = reward_system.redeem_reward(
        reward_id=request.reward_id,
        user_id=request.user_id
    )
    
    return result


@app.get("/api/trading/donation/projects")
async def get_donation_projects(category: Optional[str] = None):
    """
    获取捐赠项目列表
    """
    projects = donation_manager.get_available_projects(category=category)
    
    return {
        "success": True,
        "count": len(projects),
        "data": [
            {
                "id": p.id,
                "name": p.name,
                "description": p.description,
                "category": p.category,
                "location": p.location,
                "required_credits_min": p.required_credits_min,
                "required_credits_max": p.required_credits_max,
                "impact_description": p.impact_description,
                "organization": p.organization,
                "total_donated_credits": p.total_donated_credits,
                "target_credits": p.target_credits,
                "progress_percent": round(p.total_donated_credits / p.target_credits * 100, 2) if p.target_credits > 0 else 0
            }
            for p in projects
        ]
    }


@app.post("/api/trading/donation")
async def make_donation(request: DonationRequest):
    """
    捐赠碳额度
    """
    result = donation_manager.donate(
        project_id=request.project_id,
        amount=request.amount,
        user_id=request.user_id
    )
    
    return result


@app.get("/api/factors")
async def get_carbon_factors():
    """
    获取碳排放因子列表
    """
    factors = calculator.get_emission_factors()
    
    result = {}
    for category, subcategories in factors.items():
        result[category] = {}
        for subcat, factor in subcategories.items():
            result[category][subcat] = {
                "factor": factor.factor,
                "unit": factor.unit,
                "description": factor.description,
                "source": factor.source,
                "uncertainty": factor.uncertainty
            }
    
    return {
        "success": True,
        "data": result
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
