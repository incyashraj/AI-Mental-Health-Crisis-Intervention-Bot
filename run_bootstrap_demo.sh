#!/bin/bash

# AI Mental Health Crisis Intervention Bot - Bootstrap Demo Execution
# This script runs the complete bootstrap development and demonstration

set -e  # Exit on any error

echo "🚀 AI MENTAL HEALTH CRISIS INTERVENTION BOT - BOOTSTRAP DEMO"
echo "=" * 70
echo "🎯 Objective: Demonstrate real crisis detection AI for funding pitch"
echo "💰 Budget: \$0-10/month (AWS Free Tier + Google Colab Pro)"
echo "🏥 Standard: Clinical-grade performance (>90% accuracy, <200ms latency)"
echo "=" * 70
echo

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is required but not installed"
    exit 1
fi

# Check if pip is available
if ! command -v pip3 &> /dev/null && ! command -v pip &> /dev/null; then
    echo "❌ pip is required but not installed"
    exit 1
fi

# Determine pip command
if command -v pip3 &> /dev/null; then
    PIP_CMD="pip3"
else
    PIP_CMD="pip"
fi

echo "🔍 Step 1: Environment Validation"
echo "Running bootstrap environment validation..."
python3 validate_bootstrap_setup.py

if [ $? -ne 0 ]; then
    echo "❌ Environment validation failed"
    echo "Please fix the issues above before proceeding"
    exit 1
fi

echo
echo "✅ Environment validation passed!"
echo

# Ask user if they want to install dependencies
echo "📦 Step 2: Dependencies Installation"
echo "This will install ML dependencies (~2GB download)"
read -p "Install dependencies now? This may take 10-20 minutes. (y/N): " -n 1 -r
echo

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "Installing bootstrap dependencies..."
    $PIP_CMD install -r requirements-bootstrap.txt

    if [ $? -ne 0 ]; then
        echo "❌ Dependency installation failed"
        echo "Try running manually: $PIP_CMD install -r requirements-bootstrap.txt"
        exit 1
    fi

    echo "✅ Dependencies installed successfully!"
else
    echo "⚠️  Dependencies not installed. You'll need to install them manually:"
    echo "   $PIP_CMD install -r requirements-bootstrap.txt"
    echo
fi

echo
echo "🤖 Step 3: Crisis Detection Training & Demo"
echo "This will:"
echo "  - Download clinical datasets"
echo "  - Train ClinicalBERT crisis detection model"
echo "  - Benchmark performance against clinical standards"
echo "  - Generate investor demonstration materials"
echo

read -p "Run complete bootstrap training? This may take 45-80 minutes. (y/N): " -n 1 -r
echo

if [[ $REPLY =~ ^[Yy]$ ]]; then
    echo "🚀 Starting complete bootstrap training pipeline..."
    python3 bootstrap_train_and_deploy.py

    if [ $? -eq 0 ]; then
        echo
        echo "🎉 BOOTSTRAP TRAINING COMPLETED SUCCESSFULLY!"
        echo "📊 Check data/investor_demonstration_report.json for complete results"
        echo
        echo "🚀 Next Steps - API Testing:"
        echo "1. Start API: python -m uvicorn src.api.crisis_detection_api:app --reload"
        echo "2. Open browser: http://localhost:8000/docs"
        echo "3. Test endpoint: http://localhost:8000/test-endpoint"
        echo
        echo "💰 READY FOR FUNDING PITCH!"
    else
        echo "❌ Bootstrap training failed"
        echo "Check logs/bootstrap_training.log for details"
        exit 1
    fi
else
    echo "⚠️  Training skipped. Run manually with:"
    echo "   python3 bootstrap_train_and_deploy.py"
    echo
fi

echo
echo "📋 Additional Commands:"
echo "  Validate environment: python3 validate_bootstrap_setup.py"
echo "  Start API server:     python -m uvicorn src.api.crisis_detection_api:app --reload"
echo "  View documentation:   http://localhost:8000/docs"
echo "  Test crisis detection: http://localhost:8000/test-endpoint"
echo

echo "🎯 BOOTSTRAP DEMO SCRIPT COMPLETED!"
echo "Check README_BOOTSTRAP.md for detailed usage instructions"