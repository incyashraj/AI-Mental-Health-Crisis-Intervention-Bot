#!/usr/bin/env python3
"""
Interactive Crisis Detection Testing
Test your own text inputs with the AI Mental Health Crisis Bot
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from bootstrap_minimal_demo import MinimalCrisisDetector
import json

def interactive_test():
    print("🚨 AI MENTAL HEALTH CRISIS INTERVENTION BOT")
    print("🧪 INTERACTIVE TESTING MODE")
    print("=" * 60)
    print("Type messages to test crisis detection. Type 'quit' to exit.")
    print("⚠️  This is for technical demonstration only - not medical advice")
    print("=" * 60)

    # Initialize detector
    detector = MinimalCrisisDetector()

    while True:
        try:
            # Get user input
            text = input("\n💬 Enter text to analyze: ").strip()

            if text.lower() in ['quit', 'exit', 'q']:
                print("👋 Goodbye!")
                break

            if not text:
                continue

            # Analyze text
            print("\n🔍 Analyzing...")
            result = detector.analyze_crisis_probability(text)

            # Display results
            print(f"\n📊 CRISIS DETECTION RESULTS:")
            print(f"   Risk Level: {result['risk_level']}")
            print(f"   Crisis Probability: {result['crisis_probability']:.1%}")
            print(f"   Confidence: {result['confidence']:.1%}")
            print(f"   Recommended Action: {result['recommended_action']}")

            # Show detected indicators
            if result['detected_indicators']:
                print(f"\n🚨 Detected Crisis Indicators:")
                for indicator in result['detected_indicators']:
                    print(f"   • {indicator['category']}: {', '.join(indicator['matches'])}")
            else:
                print(f"\n✅ No crisis indicators detected")

            # Risk level explanation
            risk_colors = {
                'IMMEDIATE': '🔴',
                'HIGH': '🟠',
                'MODERATE': '🟡',
                'LOW': '🟢',
                'MINIMAL': '⚪'
            }
            color = risk_colors.get(result['risk_level'], '⚪')
            print(f"\n{color} Risk Description: {result['risk_description']}")

        except KeyboardInterrupt:
            print("\n\n👋 Goodbye!")
            break
        except Exception as e:
            print(f"\n❌ Error: {e}")

if __name__ == "__main__":
    interactive_test()