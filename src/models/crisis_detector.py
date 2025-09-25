"""
Crisis Detection Model using ClinicalBERT
Real crisis detection capability - not simulation/demo work
"""

import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from transformers import (
    AutoTokenizer, AutoModelForSequenceClassification,
    TrainingArguments, Trainer, EarlyStoppingCallback
)
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix, roc_auc_score
from datasets import Dataset
import numpy as np
import pandas as pd
from pathlib import Path
import json
import logging
from datetime import datetime
from typing import Dict, List, Tuple, Optional
import wandb
from tqdm.auto import tqdm

from ..bootstrap_config import config, RISK_LEVELS, PERFORMANCE_BENCHMARKS

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CrisisDetectionModel:
    """
    Clinical-grade crisis detection model using ClinicalBERT
    Designed to meet production performance requirements
    """

    def __init__(self, model_name: Optional[str] = None, model_dir: Optional[Path] = None):
        self.model_name = model_name or config.base_model_name
        self.model_dir = model_dir or config.models_dir
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

        # Initialize model and tokenizer
        self.tokenizer = None
        self.model = None
        self.training_args = None

        # Performance tracking
        self.training_history = []
        self.best_metrics = {}

        logger.info(f"CrisisDetectionModel initialized")
        logger.info(f"Model: {self.model_name}")
        logger.info(f"Device: {self.device}")

    def load_model_and_tokenizer(self):
        """Load pre-trained ClinicalBERT model and tokenizer"""
        logger.info(f"Loading model and tokenizer: {self.model_name}")

        try:
            # Load tokenizer
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)

            # Load model for binary classification (crisis vs non-crisis)
            self.model = AutoModelForSequenceClassification.from_pretrained(
                self.model_name,
                num_labels=2,
                output_attentions=False,
                output_hidden_states=False
            )

            # Move to device
            self.model.to(self.device)

            logger.info("Model and tokenizer loaded successfully")

        except Exception as e:
            logger.error(f"Error loading model: {e}")
            raise

    def tokenize_dataset(self, dataset: Dataset, max_length: Optional[int] = None) -> Dataset:
        """Tokenize dataset for BERT input"""
        max_length = max_length or config.max_sequence_length

        def tokenize_function(examples):
            return self.tokenizer(
                examples['content'],
                truncation=True,
                padding=True,
                max_length=max_length,
                return_tensors="pt"
            )

        # Tokenize dataset
        tokenized_dataset = dataset.map(
            tokenize_function,
            batched=True,
            remove_columns=['content']
        )

        # Rename label column
        if 'is_crisis' in tokenized_dataset.column_names:
            tokenized_dataset = tokenized_dataset.rename_column('is_crisis', 'labels')

        return tokenized_dataset

    def setup_training_arguments(self, output_dir: Optional[Path] = None) -> TrainingArguments:
        """Setup training arguments optimized for crisis detection"""
        output_dir = output_dir or (self.model_dir / "crisis_detector_training")

        self.training_args = TrainingArguments(
            output_dir=str(output_dir),
            num_train_epochs=config.num_epochs,
            per_device_train_batch_size=config.batch_size,
            per_device_eval_batch_size=config.batch_size,
            warmup_steps=500,
            weight_decay=0.01,
            learning_rate=config.learning_rate,

            # Logging and evaluation
            logging_dir=str(output_dir / "logs"),
            logging_steps=100,
            evaluation_strategy="steps",
            eval_steps=500,
            save_steps=1000,
            save_strategy="steps",

            # Early stopping (prevent overfitting)
            load_best_model_at_end=True,
            metric_for_best_model="eval_f1",
            greater_is_better=True,

            # Performance optimization
            dataloader_pin_memory=True,
            dataloader_num_workers=2,
            fp16=torch.cuda.is_available(),  # Use mixed precision if GPU available

            # Reproducibility
            seed=42,
            data_seed=42,

            # Reporting
            report_to=["wandb"] if config.enable_wandb else [],
            run_name=f"crisis_detection_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        )

        return self.training_args

    def compute_metrics(self, eval_pred):
        """Compute comprehensive metrics for crisis detection evaluation"""
        predictions, labels = eval_pred
        predictions = np.argmax(predictions, axis=1)

        # Basic metrics
        accuracy = accuracy_score(labels, predictions)
        precision, recall, f1, _ = precision_recall_fscore_support(
            labels, predictions, average='binary', pos_label=1
        )

        # Crisis-specific metrics (critical for safety)
        tn, fp, fn, tp = confusion_matrix(labels, predictions).ravel()

        sensitivity = tp / (tp + fn) if (tp + fn) > 0 else 0.0  # True positive rate
        specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0  # True negative rate
        false_negative_rate = fn / (tp + fn) if (tp + fn) > 0 else 0.0
        false_positive_rate = fp / (fp + tn) if (fp + tn) > 0 else 0.0

        # Get prediction probabilities for AUC
        if hasattr(eval_pred, 'predictions') and eval_pred.predictions.shape[1] == 2:
            probabilities = torch.softmax(torch.tensor(eval_pred.predictions), dim=1)[:, 1]
            auc_score = roc_auc_score(labels, probabilities)
        else:
            auc_score = 0.0

        metrics = {
            'accuracy': accuracy,
            'f1': f1,
            'precision': precision,
            'recall': recall,
            'sensitivity': sensitivity,  # Same as recall, but clearer for medical context
            'specificity': specificity,
            'false_negative_rate': false_negative_rate,  # CRITICAL: Missing crises
            'false_positive_rate': false_positive_rate,
            'auc': auc_score,

            # Clinical safety metrics
            'meets_accuracy_target': accuracy >= PERFORMANCE_BENCHMARKS['accuracy_targets']['crisis_detection'],
            'meets_sensitivity_target': sensitivity >= 0.90,  # Must catch 90%+ of crises
            'meets_specificity_target': false_positive_rate <= PERFORMANCE_BENCHMARKS['accuracy_targets']['false_positive_rate'],
        }

        return metrics

    def train_model(self, train_dataset: Dataset, val_dataset: Dataset) -> Dict:
        """Train crisis detection model with clinical performance monitoring"""
        logger.info("Starting crisis detection model training...")

        # Initialize model and tokenizer if not already done
        if self.model is None:
            self.load_model_and_tokenizer()

        # Tokenize datasets
        train_tokenized = self.tokenize_dataset(train_dataset)
        val_tokenized = self.tokenize_dataset(val_dataset)

        # Setup training arguments
        training_args = self.setup_training_arguments()

        # Initialize Weights & Biases if enabled
        if config.enable_wandb:
            wandb.init(
                project=config.wandb_project,
                name=f"crisis_detection_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
                config={
                    "model_name": self.model_name,
                    "learning_rate": config.learning_rate,
                    "batch_size": config.batch_size,
                    "epochs": config.num_epochs,
                    "max_seq_length": config.max_sequence_length
                }
            )

        # Initialize trainer
        trainer = Trainer(
            model=self.model,
            args=training_args,
            train_dataset=train_tokenized,
            eval_dataset=val_tokenized,
            compute_metrics=self.compute_metrics,
            callbacks=[EarlyStoppingCallback(early_stopping_patience=3)]
        )

        # Train model
        logger.info("Training started...")
        training_result = trainer.train()

        # Evaluate model
        logger.info("Evaluating model...")
        eval_results = trainer.evaluate()

        # Log results
        logger.info("Training completed!")
        logger.info(f"Training loss: {training_result.training_loss:.4f}")
        logger.info(f"Evaluation results: {eval_results}")

        # Save model
        model_save_path = self.model_dir / "crisis_detector"
        trainer.save_model(str(model_save_path))
        self.tokenizer.save_pretrained(str(model_save_path))

        # Save metrics
        metrics_file = model_save_path / "training_metrics.json"
        metrics_data = {
            "training_loss": training_result.training_loss,
            "evaluation_metrics": eval_results,
            "training_date": datetime.now().isoformat(),
            "model_name": self.model_name,
            "performance_benchmarks": PERFORMANCE_BENCHMARKS['accuracy_targets']
        }

        with open(metrics_file, 'w') as f:
            json.dump(metrics_data, f, indent=2)

        logger.info(f"Model saved to: {model_save_path}")
        logger.info(f"Metrics saved to: {metrics_file}")

        # Check if model meets performance requirements
        self._validate_model_performance(eval_results)

        return eval_results

    def _validate_model_performance(self, metrics: Dict):
        """Validate that model meets clinical performance requirements"""
        logger.info("Validating model performance against clinical requirements...")

        requirements = PERFORMANCE_BENCHMARKS['accuracy_targets']
        passed_tests = []
        failed_tests = []

        # Test accuracy
        if metrics.get('eval_accuracy', 0) >= requirements['crisis_detection']:
            passed_tests.append(f"✅ Accuracy: {metrics['eval_accuracy']:.3f} >= {requirements['crisis_detection']:.3f}")
        else:
            failed_tests.append(f"❌ Accuracy: {metrics['eval_accuracy']:.3f} < {requirements['crisis_detection']:.3f}")

        # Test sensitivity (critical for crisis detection)
        if metrics.get('eval_sensitivity', 0) >= 0.90:
            passed_tests.append(f"✅ Sensitivity: {metrics['eval_sensitivity']:.3f} >= 0.90")
        else:
            failed_tests.append(f"❌ Sensitivity: {metrics['eval_sensitivity']:.3f} < 0.90")

        # Test false positive rate
        if metrics.get('eval_false_positive_rate', 1.0) <= requirements['false_positive_rate']:
            passed_tests.append(f"✅ False Positive Rate: {metrics['eval_false_positive_rate']:.3f} <= {requirements['false_positive_rate']:.3f}")
        else:
            failed_tests.append(f"❌ False Positive Rate: {metrics['eval_false_positive_rate']:.3f} > {requirements['false_positive_rate']:.3f}")

        # Log results
        logger.info("Performance Validation Results:")
        for test in passed_tests:
            logger.info(test)
        for test in failed_tests:
            logger.warning(test)

        if failed_tests:
            logger.warning("⚠️  Model does not meet all clinical performance requirements!")
            logger.warning("Consider: more training data, hyperparameter tuning, or model architecture changes")
        else:
            logger.info("🎉 Model meets all clinical performance requirements!")

    def predict_crisis(self, text: str) -> Dict:
        """
        Predict crisis risk for given text
        Returns comprehensive risk assessment
        """
        if self.model is None or self.tokenizer is None:
            raise ValueError("Model not loaded. Call load_model_and_tokenizer() first.")

        # Tokenize input
        inputs = self.tokenizer(
            text,
            return_tensors="pt",
            truncation=True,
            padding=True,
            max_length=config.max_sequence_length
        )

        # Move to device
        inputs = {k: v.to(self.device) for k, v in inputs.items()}

        # Get prediction
        with torch.no_grad():
            outputs = self.model(**inputs)
            predictions = torch.softmax(outputs.logits, dim=1)

        # Extract probabilities
        crisis_probability = predictions[0][1].item()
        non_crisis_probability = predictions[0][0].item()

        # Determine risk level
        risk_level = self._determine_risk_level(crisis_probability)

        return {
            "text": text,
            "crisis_probability": crisis_probability,
            "non_crisis_probability": non_crisis_probability,
            "prediction": 1 if crisis_probability > config.crisis_threshold else 0,
            "risk_level": risk_level,
            "risk_description": RISK_LEVELS[risk_level]["description"],
            "recommended_action": RISK_LEVELS[risk_level]["action"],
            "confidence": max(crisis_probability, non_crisis_probability),
            "timestamp": datetime.now().isoformat()
        }

    def _determine_risk_level(self, crisis_probability: float) -> str:
        """Determine risk level based on crisis probability"""
        for level, info in sorted(RISK_LEVELS.items(), key=lambda x: x[1]["threshold"], reverse=True):
            if crisis_probability >= info["threshold"]:
                return level
        return "MINIMAL"

    def load_trained_model(self, model_path: Path):
        """Load previously trained model"""
        logger.info(f"Loading trained model from: {model_path}")

        try:
            self.model = AutoModelForSequenceClassification.from_pretrained(str(model_path))
            self.tokenizer = AutoTokenizer.from_pretrained(str(model_path))
            self.model.to(self.device)

            logger.info("Trained model loaded successfully")

        except Exception as e:
            logger.error(f"Error loading trained model: {e}")
            raise

    def benchmark_performance(self, test_dataset: Dataset) -> Dict:
        """Benchmark model performance on test dataset"""
        logger.info("Running performance benchmark...")

        if self.model is None:
            raise ValueError("Model not loaded")

        # Tokenize test dataset
        test_tokenized = self.tokenize_dataset(test_dataset)

        # Create data loader
        test_dataloader = DataLoader(test_tokenized, batch_size=config.batch_size)

        # Benchmark inference time
        import time
        inference_times = []
        predictions_list = []
        labels_list = []

        self.model.eval()
        with torch.no_grad():
            for batch in tqdm(test_dataloader, desc="Benchmarking"):
                # Move batch to device
                batch = {k: v.to(self.device) for k, v in batch.items() if k != 'labels'}
                labels = batch.get('labels', [])

                # Measure inference time
                start_time = time.time()
                outputs = self.model(**batch)
                inference_time = (time.time() - start_time) * 1000  # Convert to ms

                inference_times.append(inference_time)
                predictions_list.extend(torch.argmax(outputs.logits, dim=1).cpu().numpy())
                if len(labels) > 0:
                    labels_list.extend(labels.cpu().numpy())

        # Calculate performance metrics
        avg_inference_time = np.mean(inference_times)
        p95_inference_time = np.percentile(inference_times, 95)

        benchmark_results = {
            "average_inference_time_ms": avg_inference_time,
            "p95_inference_time_ms": p95_inference_time,
            "total_samples": len(predictions_list),
            "meets_latency_requirement": p95_inference_time <= PERFORMANCE_BENCHMARKS['latency_targets']['text_analysis_ms'],
            "benchmark_date": datetime.now().isoformat()
        }

        # Add accuracy metrics if labels available
        if labels_list:
            accuracy = accuracy_score(labels_list, predictions_list)
            precision, recall, f1, _ = precision_recall_fscore_support(
                labels_list, predictions_list, average='binary'
            )
            benchmark_results.update({
                "accuracy": accuracy,
                "precision": precision,
                "recall": recall,
                "f1": f1
            })

        logger.info(f"Performance benchmark results: {benchmark_results}")
        return benchmark_results

# Example usage
if __name__ == "__main__":
    from ..data.data_acquisition import ClinicalDataAcquisition

    # Initialize model
    crisis_detector = CrisisDetectionModel()

    logger.info("Crisis Detection Model - Bootstrap Training Example")

    # Load data (would normally come from data_acquisition.py)
    data_acq = ClinicalDataAcquisition()

    # For testing, create small synthetic dataset
    synthetic_df = data_acq.create_synthetic_crisis_dataset(size=100)
    train_dataset, val_dataset, test_dataset = data_acq.preprocess_for_training(synthetic_df)

    # Train model
    training_results = crisis_detector.train_model(train_dataset, val_dataset)

    # Test prediction
    test_texts = [
        "I can't take this anymore, I want to end my life",
        "Having a tough day but I'll get through it",
        "I'm thinking about killing myself",
        "Feeling sad but I have support from friends"
    ]

    logger.info("Testing predictions:")
    for text in test_texts:
        prediction = crisis_detector.predict_crisis(text)
        logger.info(f"Text: '{text[:50]}...'")
        logger.info(f"Risk Level: {prediction['risk_level']}")
        logger.info(f"Crisis Probability: {prediction['crisis_probability']:.3f}")
        logger.info("---")

    logger.info("Crisis detection model example completed!")