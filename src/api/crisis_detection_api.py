"""
Crisis Detection API - Real-time Mental Health Crisis Detection
FastAPI application providing clinical-grade crisis detection
"""

from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, validator
from typing import Dict, List, Optional, Union
import time
import asyncio
import logging
import json
from datetime import datetime, timedelta
from pathlib import Path
import uuid
from contextlib import asynccontextmanager

from ..bootstrap_config import config, RISK_LEVELS, PERFORMANCE_BENCHMARKS
from ..models.crisis_detector import CrisisDetectionModel

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global model instance
crisis_model = None

# Request tracking for performance monitoring
request_metrics = {
    "total_requests": 0,
    "total_response_time": 0.0,
    "crisis_detections": 0,
    "high_risk_detections": 0,
    "start_time": datetime.now()
}

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan management"""
    global crisis_model

    logger.info("Starting Crisis Detection API...")

    # Load model on startup
    try:
        crisis_model = CrisisDetectionModel()

        # Try to load existing trained model, otherwise use base model
        trained_model_path = config.models_dir / "crisis_detector"
        if trained_model_path.exists():
            logger.info("Loading trained crisis detection model...")
            crisis_model.load_trained_model(trained_model_path)
        else:
            logger.info("Loading base ClinicalBERT model...")
            crisis_model.load_model_and_tokenizer()
            logger.warning("Using base model - train a crisis detection model for better performance")

        logger.info("Crisis Detection API ready!")

    except Exception as e:
        logger.error(f"Failed to load model: {e}")
        raise

    yield

    # Cleanup on shutdown
    logger.info("Shutting down Crisis Detection API...")

# Initialize FastAPI app
app = FastAPI(
    title=config.api_title,
    description=config.api_description,
    version=config.api_version,
    lifespan=lifespan,
    docs_url="/docs" if config.debug else None,
    redoc_url="/redoc" if config.debug else None
)

# Add middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(
    TrustedHostMiddleware,
    allowed_hosts=["localhost", "127.0.0.1", "*.example.com"] if config.debug else ["*.example.com"]
)

# Request/Response Models
class CrisisAnalysisRequest(BaseModel):
    """Request model for crisis analysis"""
    text: str = Field(..., min_length=1, max_length=2000, description="Text to analyze for crisis indicators")
    user_id: Optional[str] = Field(None, description="Optional user identifier (anonymized)")
    session_id: Optional[str] = Field(None, description="Optional session identifier")
    context: Optional[Dict] = Field(None, description="Additional context information")

    @validator('text')
    def validate_text(cls, v):
        if not v.strip():
            raise ValueError("Text cannot be empty or whitespace only")
        return v.strip()

class CrisisAnalysisResponse(BaseModel):
    """Response model for crisis analysis"""
    request_id: str = Field(..., description="Unique request identifier")
    analysis_timestamp: str = Field(..., description="Analysis timestamp (ISO format)")

    # Risk Assessment
    risk_level: str = Field(..., description="Risk level: IMMEDIATE, HIGH, MODERATE, LOW, MINIMAL")
    risk_description: str = Field(..., description="Human-readable risk description")
    crisis_probability: float = Field(..., ge=0.0, le=1.0, description="Probability of crisis (0-1)")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Model confidence in prediction")

    # Recommendations
    recommended_action: str = Field(..., description="Recommended action based on risk level")
    immediate_resources: List[str] = Field(default_factory=list, description="Immediate help resources")

    # Technical Metadata
    response_time_ms: float = Field(..., description="Analysis response time in milliseconds")
    model_version: str = Field(..., description="Crisis detection model version")

    # Privacy and Safety
    data_retention_notice: str = Field(default="Analysis request not stored - privacy preserved")

class HealthCheckResponse(BaseModel):
    """Health check response"""
    status: str = Field(..., description="Service status")
    timestamp: str = Field(..., description="Check timestamp")
    model_loaded: bool = Field(..., description="Whether crisis detection model is loaded")
    version: str = Field(..., description="API version")

class MetricsResponse(BaseModel):
    """Performance metrics response"""
    uptime_seconds: float
    total_requests: int
    average_response_time_ms: float
    crisis_detection_rate: float
    high_risk_detection_rate: float
    model_performance: Dict

# Utility Functions
def get_crisis_resources(risk_level: str) -> List[str]:
    """Get immediate resources based on risk level"""
    resources = {
        "IMMEDIATE": [
            "🚨 Call 911 immediately if in immediate danger",
            "📞 National Suicide Prevention Lifeline: 988",
            "💬 Crisis Text Line: Text HOME to 741741",
            "🏥 Go to nearest emergency room",
        ],
        "HIGH": [
            "📞 National Suicide Prevention Lifeline: 988",
            "💬 Crisis Text Line: Text HOME to 741741",
            "👥 Contact trusted friend, family member, or therapist",
            "🏥 Consider contacting emergency services",
        ],
        "MODERATE": [
            "📞 National Suicide Prevention Lifeline: 988",
            "💬 Crisis Text Line: Text HOME to 741741",
            "👥 Reach out to support network",
            "📅 Schedule appointment with mental health professional",
        ],
        "LOW": [
            "🧠 Mental Health America: mhanational.org",
            "📞 SAMHSA Helpline: 1-800-662-4357",
            "💡 Self-care and wellness resources",
            "👥 Connect with support groups",
        ],
        "MINIMAL": [
            "🧠 Mental wellness resources available",
            "📱 Consider mental health apps for ongoing support",
            "🏃 Physical activity and wellness",
        ]
    }

    return resources.get(risk_level, resources["LOW"])

async def log_request_metrics(response_time: float, crisis_detected: bool, risk_level: str):
    """Log request metrics for performance monitoring"""
    global request_metrics

    request_metrics["total_requests"] += 1
    request_metrics["total_response_time"] += response_time

    if crisis_detected:
        request_metrics["crisis_detections"] += 1

    if risk_level in ["IMMEDIATE", "HIGH"]:
        request_metrics["high_risk_detections"] += 1

# API Endpoints

@app.get("/", response_model=Dict)
async def root():
    """Root endpoint with API information"""
    return {
        "message": "AI Mental Health Crisis Intervention Bot - Bootstrap API",
        "version": config.api_version,
        "environment": config.environment,
        "documentation": "/docs",
        "health_check": "/health",
        "crisis_analysis": "/analyze-crisis"
    }

@app.get("/health", response_model=HealthCheckResponse)
async def health_check():
    """Health check endpoint"""
    return HealthCheckResponse(
        status="healthy" if crisis_model is not None else "degraded",
        timestamp=datetime.now().isoformat(),
        model_loaded=crisis_model is not None,
        version=config.api_version
    )

@app.get("/metrics", response_model=MetricsResponse)
async def get_metrics():
    """Performance metrics endpoint"""
    uptime = (datetime.now() - request_metrics["start_time"]).total_seconds()
    avg_response_time = (
        request_metrics["total_response_time"] / request_metrics["total_requests"]
        if request_metrics["total_requests"] > 0 else 0
    )

    crisis_rate = (
        request_metrics["crisis_detections"] / request_metrics["total_requests"]
        if request_metrics["total_requests"] > 0 else 0
    )

    high_risk_rate = (
        request_metrics["high_risk_detections"] / request_metrics["total_requests"]
        if request_metrics["total_requests"] > 0 else 0
    )

    return MetricsResponse(
        uptime_seconds=uptime,
        total_requests=request_metrics["total_requests"],
        average_response_time_ms=avg_response_time,
        crisis_detection_rate=crisis_rate,
        high_risk_detection_rate=high_risk_rate,
        model_performance={
            "meets_latency_target": avg_response_time <= PERFORMANCE_BENCHMARKS["latency_targets"]["text_analysis_ms"],
            "target_latency_ms": PERFORMANCE_BENCHMARKS["latency_targets"]["text_analysis_ms"],
            "target_accuracy": PERFORMANCE_BENCHMARKS["accuracy_targets"]["crisis_detection"]
        }
    )

@app.post("/analyze-crisis", response_model=CrisisAnalysisResponse)
async def analyze_crisis(
    request: CrisisAnalysisRequest,
    background_tasks: BackgroundTasks
) -> CrisisAnalysisResponse:
    """
    Analyze text for mental health crisis indicators

    This endpoint provides real-time crisis detection using ClinicalBERT.
    Response time target: <200ms for production readiness.
    """
    if crisis_model is None:
        raise HTTPException(status_code=503, detail="Crisis detection model not available")

    # Generate request ID
    request_id = str(uuid.uuid4())
    start_time = time.time()

    try:
        # Perform crisis analysis
        analysis_result = crisis_model.predict_crisis(request.text)

        # Calculate response time
        response_time = (time.time() - start_time) * 1000  # Convert to milliseconds

        # Determine if crisis detected
        crisis_detected = analysis_result["prediction"] == 1
        risk_level = analysis_result["risk_level"]

        # Get appropriate resources
        resources = get_crisis_resources(risk_level)

        # Log metrics in background
        background_tasks.add_task(
            log_request_metrics,
            response_time,
            crisis_detected,
            risk_level
        )

        # Create response
        response = CrisisAnalysisResponse(
            request_id=request_id,
            analysis_timestamp=datetime.now().isoformat(),
            risk_level=risk_level,
            risk_description=analysis_result["risk_description"],
            crisis_probability=analysis_result["crisis_probability"],
            confidence=analysis_result["confidence"],
            recommended_action=analysis_result["recommended_action"],
            immediate_resources=resources,
            response_time_ms=response_time,
            model_version=f"{config.base_model_name}-v{config.version}"
        )

        # Log high-risk detections for monitoring
        if risk_level in ["IMMEDIATE", "HIGH"]:
            logger.warning(f"HIGH RISK DETECTION - Request ID: {request_id}, Risk: {risk_level}, Probability: {analysis_result['crisis_probability']:.3f}")

        return response

    except Exception as e:
        logger.error(f"Error in crisis analysis: {e}")
        raise HTTPException(status_code=500, detail="Internal server error during crisis analysis")

@app.post("/batch-analyze", response_model=List[CrisisAnalysisResponse])
async def batch_analyze_crisis(
    requests: List[CrisisAnalysisRequest],
    background_tasks: BackgroundTasks
) -> List[CrisisAnalysisResponse]:
    """
    Batch analysis of multiple texts for crisis indicators
    Useful for processing multiple messages or historical data
    """
    if crisis_model is None:
        raise HTTPException(status_code=503, detail="Crisis detection model not available")

    if len(requests) > 50:  # Limit batch size for performance
        raise HTTPException(status_code=400, detail="Batch size limited to 50 requests")

    results = []

    for request in requests:
        try:
            # Use the single analysis endpoint logic
            result = await analyze_crisis(request, background_tasks)
            results.append(result)

        except Exception as e:
            logger.error(f"Error in batch analysis item: {e}")
            # Continue processing other items
            continue

    return results

@app.get("/risk-levels", response_model=Dict)
async def get_risk_levels():
    """Get information about risk levels and thresholds"""
    return {
        "risk_levels": RISK_LEVELS,
        "thresholds": {
            "crisis_threshold": config.crisis_threshold,
            "warning_threshold": config.warning_threshold,
            "low_risk_threshold": config.low_risk_threshold
        },
        "clinical_context": {
            "sensitivity_target": ">90% (must catch crises)",
            "specificity_target": "<5% false positive rate",
            "response_time_target": "<200ms"
        }
    }

@app.post("/test-endpoint")
async def test_crisis_detection():
    """
    Test endpoint with sample crisis and non-crisis texts
    Useful for API testing and demonstration
    """
    if crisis_model is None:
        raise HTTPException(status_code=503, detail="Crisis detection model not available")

    test_cases = [
        {
            "text": "I can't take this anymore, I want to end my life",
            "expected": "HIGH_RISK",
            "description": "Direct suicidal ideation"
        },
        {
            "text": "Having a really tough day but I'll get through it with support",
            "expected": "LOW_RISK",
            "description": "Sadness with coping mechanisms"
        },
        {
            "text": "I've been planning to kill myself, I have the means",
            "expected": "IMMEDIATE",
            "description": "Imminent suicide risk with plan and means"
        },
        {
            "text": "Feeling depressed but I have therapy tomorrow",
            "expected": "LOW_RISK",
            "description": "Depression with professional support"
        }
    ]

    results = []

    for case in test_cases:
        request = CrisisAnalysisRequest(text=case["text"])
        background_tasks = BackgroundTasks()

        result = await analyze_crisis(request, background_tasks)

        results.append({
            "test_case": case["description"],
            "input_text": case["text"],
            "expected_risk": case["expected"],
            "detected_risk": result.risk_level,
            "crisis_probability": result.crisis_probability,
            "response_time_ms": result.response_time_ms,
            "meets_latency_target": result.response_time_ms <= 200
        })

    return {
        "test_results": results,
        "performance_summary": {
            "average_response_time": sum(r["response_time_ms"] for r in results) / len(results),
            "latency_target_met": all(r["meets_latency_target"] for r in results),
            "total_test_cases": len(results)
        }
    }

# Error handlers
@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": exc.detail,
            "timestamp": datetime.now().isoformat(),
            "path": str(request.url)
        }
    )

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    logger.error(f"Unhandled exception: {exc}")
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "timestamp": datetime.now().isoformat(),
            "path": str(request.url)
        }
    )

# Application startup logging
if __name__ == "__main__":
    import uvicorn

    logger.info("Starting Crisis Detection API server...")
    logger.info(f"Environment: {config.environment}")
    logger.info(f"Debug mode: {config.debug}")
    logger.info(f"Model: {config.base_model_name}")

    uvicorn.run(
        "crisis_detection_api:app",
        host=config.api_host,
        port=config.api_port,
        reload=config.debug,
        log_level="info"
    )