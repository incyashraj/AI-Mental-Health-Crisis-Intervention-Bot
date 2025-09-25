"""
Bootstrap Configuration for AI Mental Health Crisis Intervention Bot
Free/Low-Cost Development Configuration
"""

import os
from pathlib import Path
from typing import Dict, List, Optional
try:
    from pydantic_settings import BaseSettings
    from pydantic import Field
except ImportError:
    # Fallback for older pydantic versions or when pydantic-settings not installed
    try:
        from pydantic import BaseSettings, Field
    except ImportError:
        # Create a simple BaseSettings replacement for bootstrap validation
        class BaseSettings:
            def __init__(self, **kwargs):
                for key, value in kwargs.items():
                    setattr(self, key, value)

        def Field(**kwargs):
            return kwargs.get('default', None)

class BootstrapConfig(BaseSettings):
    """Bootstrap development configuration using free/low-cost resources"""

    # Project Configuration
    project_name: str = Field(default="ai-mhci-bot-bootstrap")
    version: str = Field(default="0.1.0")
    debug: bool = Field(default=True)

    # Data Directories
    data_dir: Path = Field(default=Path("data"))
    models_dir: Path = Field(default=Path("models"))
    logs_dir: Path = Field(default=Path("logs"))
    cache_dir: Path = Field(default=Path(".cache"))

    # Model Configuration
    base_model_name: str = Field(default="emilyalsentzer/Bio_ClinicalBERT")
    max_sequence_length: int = Field(default=512)
    batch_size: int = Field(default=16)
    learning_rate: float = Field(default=2e-5)
    num_epochs: int = Field(default=3)

    # Crisis Detection Thresholds (Clinical-based)
    crisis_threshold: float = Field(default=0.7)
    warning_threshold: float = Field(default=0.5)
    low_risk_threshold: float = Field(default=0.3)

    # Performance Requirements (Same as Production)
    max_response_time_ms: int = Field(default=200)
    min_accuracy: float = Field(default=0.90)
    max_false_positive_rate: float = Field(default=0.05)

    # Free Tier Resource Limits
    aws_free_tier: bool = Field(default=True)
    max_daily_requests: int = Field(default=1000)
    max_concurrent_requests: int = Field(default=10)

    # Privacy Configuration (Basic implementation)
    enable_differential_privacy: bool = Field(default=True)
    privacy_epsilon: float = Field(default=1.0)
    enable_data_anonymization: bool = Field(default=True)

    # Datasets Configuration
    datasets: Dict[str, Dict] = {
        "reddit_mental_health": {
            "url": "https://huggingface.co/datasets/mrjunos/depression-reddit-cleaned",
            "type": "huggingface",
            "license": "public_domain",
            "size_mb": 50
        },
        "clpsych_2015": {
            "url": "https://www.clpsych.org/shared-tasks-and-datasets/",
            "type": "academic",
            "license": "research_only",
            "description": "Depression detection dataset"
        },
        "daic_woz": {
            "url": "https://dcapswoz.ict.usc.edu/",
            "type": "research",
            "license": "research_agreement",
            "description": "Depression interview corpus"
        }
    }

    # API Configuration
    api_title: str = Field(default="MHCI Bot Crisis Detection API")
    api_description: str = Field(default="Real-time mental health crisis detection - Bootstrap Demo")
    api_version: str = Field(default="0.1.0")
    api_host: str = Field(default="0.0.0.0")
    api_port: int = Field(default=8000)

    # Monitoring Configuration (Free tier)
    enable_wandb: bool = Field(default=False)  # Disabled for basic validation
    wandb_project: str = Field(default="mhci-bot-bootstrap")
    enable_metrics_collection: bool = Field(default=True)

    # AWS Free Tier Configuration
    aws_region: str = Field(default="us-east-1")
    s3_bucket_prefix: str = Field(default="mhci-bootstrap")
    use_ec2_free_tier: bool = Field(default=True)
    ec2_instance_type: str = Field(default="t2.micro")

    # Development Environment
    environment: str = Field(default="bootstrap")
    log_level: str = Field(default="INFO")
    enable_cors: bool = Field(default=True)
    cors_origins: List[str] = Field(default=["*"])

    def __init__(self, **kwargs):
        # Simple initialization for bootstrap validation
        if hasattr(super(), '__init__'):
            try:
                super().__init__(**kwargs)
            except:
                # Fallback initialization
                for key, value in kwargs.items():
                    setattr(self, key, value)

        # Set default values if not provided
        for attr_name in dir(self):
            if not attr_name.startswith('_') and not hasattr(self, attr_name):
                field_default = getattr(self.__class__, attr_name, None)
                if field_default and hasattr(field_default, 'default'):
                    setattr(self, attr_name, field_default.default)

# Global configuration instance
config = BootstrapConfig()

# Create directories if they don't exist
for directory in [config.data_dir, config.models_dir, config.logs_dir, config.cache_dir]:
    directory.mkdir(exist_ok=True, parents=True)

# Clinical Risk Assessment Mapping
RISK_LEVELS = {
    "IMMEDIATE": {
        "threshold": 0.8,
        "description": "Immediate crisis intervention required",
        "color": "#FF0000",
        "action": "emergency_contact"
    },
    "HIGH": {
        "threshold": 0.7,
        "description": "High risk - professional support recommended",
        "color": "#FF6600",
        "action": "professional_referral"
    },
    "MODERATE": {
        "threshold": 0.5,
        "description": "Moderate concern - monitoring recommended",
        "color": "#FFAA00",
        "action": "supportive_resources"
    },
    "LOW": {
        "threshold": 0.3,
        "description": "Low risk - general wellness resources",
        "color": "#00AA00",
        "action": "wellness_resources"
    },
    "MINIMAL": {
        "threshold": 0.0,
        "description": "Minimal or no identified risk",
        "color": "#00FF00",
        "action": "no_action"
    }
}

# Clinical Keywords for Crisis Detection (Research-based)
CRISIS_INDICATORS = {
    "suicidal_ideation": [
        "kill myself", "end my life", "want to die", "suicide", "suicidal",
        "not worth living", "better off dead", "end it all", "take my own life",
        "going to kill myself", "planning to die", "want to be dead",
        "wish I was dead", "thinking about killing myself"
    ],
    "self_harm": [
        "hurt myself", "cut myself", "self-harm", "self harm", "cutting",
        "burning myself", "harm myself", "injure myself", "cutting deeper",
        "been cutting", "hurting myself"
    ],
    "hopelessness": [
        "no hope", "hopeless", "pointless", "no future", "give up",
        "nothing matters", "no point", "worthless", "useless",
        "never get better", "no way out", "trapped"
    ],
    "severe_depression": [
        "can't go on", "too much pain", "unbearable", "can't take it",
        "too hard", "exhausted", "empty inside", "numb",
        "can't take this anymore", "too much to bear"
    ],
    "crisis_language": [
        "help me", "need help", "crisis", "emergency", "desperate",
        "last resort", "final option", "goodbye", "sorry everyone",
        "final message", "this is it", "can't anymore"
    ],
    "plan_and_means": [
        "have the pills", "have a plan", "ready to", "tonight",
        "going to do it", "pills ready", "rope", "gun",
        "bridge", "final time", "last time"
    ],
    "burden_beliefs": [
        "burden", "better off without me", "everyone would be better",
        "just a burden", "waste of space", "shouldn't exist"
    ]
}

# Performance Benchmarks (Production Standards)
PERFORMANCE_BENCHMARKS = {
    "accuracy_targets": {
        "crisis_detection": 0.92,
        "risk_classification": 0.88,
        "false_positive_rate": 0.05,
        "false_negative_rate": 0.02  # Critical - cannot miss crises
    },
    "latency_targets": {
        "text_analysis_ms": 150,
        "risk_scoring_ms": 50,
        "total_response_ms": 200
    },
    "throughput_targets": {
        "requests_per_minute": 1000,
        "concurrent_users": 100,
        "daily_capacity": 100000
    }
}

print(f"Bootstrap configuration loaded for {config.project_name} v{config.version}")
print(f"Environment: {config.environment}")
print(f"Data directory: {config.data_dir.absolute()}")
print(f"Models directory: {config.models_dir.absolute()}")