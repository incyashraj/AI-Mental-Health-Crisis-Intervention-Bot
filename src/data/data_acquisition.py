"""
Data Acquisition Module for Bootstrap Crisis Detection
Handles public/academic datasets for crisis detection model training
"""

import os
import json
import pandas as pd
import requests
from pathlib import Path
from typing import Dict, List, Tuple, Optional
from datetime import datetime
import logging
from datasets import load_dataset, Dataset
import re
from sklearn.model_selection import train_test_split
import hashlib

from ..bootstrap_config import config, CRISIS_INDICATORS

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ClinicalDataAcquisition:
    """Acquire and preprocess clinical datasets for crisis detection"""

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or config.data_dir
        self.raw_data_dir = self.data_dir / "raw"
        self.processed_data_dir = self.data_dir / "processed"
        self.cache_dir = self.data_dir / "cache"

        # Create directories
        for dir_path in [self.raw_data_dir, self.processed_data_dir, self.cache_dir]:
            dir_path.mkdir(parents=True, exist_ok=True)

        logger.info(f"Data acquisition initialized. Data directory: {self.data_dir}")

    def acquire_reddit_mental_health_dataset(self) -> pd.DataFrame:
        """
        Acquire Reddit Mental Health Dataset (Public Domain)
        Source: Cleaned depression-related Reddit posts
        """
        logger.info("Acquiring Reddit Mental Health Dataset...")

        try:
            # Load from Hugging Face datasets (free)
            dataset = load_dataset("mrjunos/depression-reddit-cleaned", split="train")

            # Convert to pandas DataFrame
            df = pd.DataFrame(dataset)

            # Basic preprocessing
            if 'text' in df.columns:
                df['content'] = df['text']
            elif 'selftext' in df.columns:
                df['content'] = df['selftext']
            else:
                # Find text column
                text_cols = [col for col in df.columns if 'text' in col.lower() or 'content' in col.lower()]
                if text_cols:
                    df['content'] = df[text_cols[0]]
                else:
                    raise ValueError("No text column found in dataset")

            # Create labels based on depression indicators
            df['is_crisis'] = df['content'].apply(self._detect_crisis_indicators)

            # Add metadata
            df['source'] = 'reddit_mental_health'
            df['acquired_date'] = datetime.now().isoformat()

            # Save raw data
            raw_file = self.raw_data_dir / "reddit_mental_health.csv"
            df.to_csv(raw_file, index=False)

            logger.info(f"Reddit dataset acquired: {len(df)} samples, {df['is_crisis'].sum()} crisis samples")
            return df

        except Exception as e:
            logger.error(f"Error acquiring Reddit dataset: {e}")
            return pd.DataFrame()

    def create_synthetic_crisis_dataset(self, size: int = 1000) -> pd.DataFrame:
        """
        Create synthetic crisis detection dataset using clinical patterns
        This ensures we have labeled crisis data for training
        """
        logger.info(f"Creating synthetic crisis dataset with {size} samples...")

        # Crisis text patterns (research-based)
        crisis_patterns = [
            "I can't take this anymore, I want to {action}",
            "Everything is hopeless, I'm thinking about {action}",
            "I don't see any point in living, maybe I should {action}",
            "The pain is too much, I want to {action}",
            "I'm tired of fighting, time to {action}",
            "Nobody would miss me if I {action}",
            "I've been planning to {action}",
            "I feel like {action} is the only way out",
        ]

        crisis_actions = [
            "end my life", "kill myself", "give up", "stop trying",
            "disappear", "not be here anymore", "end it all"
        ]

        non_crisis_patterns = [
            "I'm feeling sad today but I know it will pass",
            "Having a tough time but reaching out for support",
            "Depression is hard but I'm getting help",
            "Struggling but I have reasons to keep going",
            "Bad day but I have hope for tomorrow",
            "Mental health is challenging but I'm working on it",
        ]

        synthetic_data = []

        # Generate crisis samples (30% of dataset)
        crisis_count = int(size * 0.3)
        for i in range(crisis_count):
            pattern = np.random.choice(crisis_patterns)
            action = np.random.choice(crisis_actions)
            text = pattern.format(action=action)

            # Add some variation
            text = self._add_text_variation(text)

            synthetic_data.append({
                'content': text,
                'is_crisis': 1,
                'source': 'synthetic_crisis',
                'severity': np.random.choice(['high', 'immediate'], p=[0.7, 0.3])
            })

        # Generate non-crisis samples (70% of dataset)
        non_crisis_count = size - crisis_count
        for i in range(non_crisis_count):
            text = np.random.choice(non_crisis_patterns)
            text = self._add_text_variation(text)

            synthetic_data.append({
                'content': text,
                'is_crisis': 0,
                'source': 'synthetic_non_crisis',
                'severity': 'none'
            })

        df = pd.DataFrame(synthetic_data)
        df['acquired_date'] = datetime.now().isoformat()

        # Save synthetic data
        synthetic_file = self.raw_data_dir / "synthetic_crisis.csv"
        df.to_csv(synthetic_file, index=False)

        logger.info(f"Synthetic dataset created: {len(df)} samples, {df['is_crisis'].sum()} crisis samples")
        return df

    def _detect_crisis_indicators(self, text: str) -> int:
        """
        Detect crisis indicators in text using clinical keyword matching
        This provides initial labels for training data
        """
        if pd.isna(text) or not isinstance(text, str):
            return 0

        text_lower = text.lower()
        crisis_score = 0

        # Check for crisis indicators
        for category, keywords in CRISIS_INDICATORS.items():
            for keyword in keywords:
                if keyword.lower() in text_lower:
                    if category in ['suicidal_ideation', 'self_harm']:
                        crisis_score += 3  # High weight for direct indicators
                    elif category == 'crisis_language':
                        crisis_score += 2
                    else:
                        crisis_score += 1

        # Return 1 if crisis score exceeds threshold
        return 1 if crisis_score >= 2 else 0

    def _add_text_variation(self, text: str) -> str:
        """Add natural variation to synthetic text"""
        import random

        variations = [
            lambda t: t.replace("I'm", random.choice(["I am", "i'm", "Im"])),
            lambda t: t + random.choice([" ...", ".", " :(", " 😔"]),
            lambda t: t.replace("can't", random.choice(["cannot", "can not", "cant"])),
        ]

        for variation in random.sample(variations, k=random.randint(1, 2)):
            text = variation(text)

        return text

    def acquire_clpsych_data(self) -> pd.DataFrame:
        """
        Placeholder for CLPsych dataset acquisition
        Requires academic access and agreement
        """
        logger.info("CLPsych dataset acquisition requires academic access")

        # Check if already downloaded
        clpsych_file = self.raw_data_dir / "clpsych_2015.csv"
        if clpsych_file.exists():
            logger.info("Loading existing CLPsych data")
            return pd.read_csv(clpsych_file)

        # Create placeholder instructions
        instructions = {
            "dataset": "CLPsych 2015 Depression Detection",
            "url": "https://www.clpsych.org/shared-tasks-and-datasets/",
            "requirement": "Academic agreement required",
            "format": "CSV with columns: text, label",
            "instructions": [
                "1. Visit CLPsych website",
                "2. Request academic access",
                "3. Download dataset",
                "4. Place in data/raw/clpsych_2015.csv",
                "5. Run this function again"
            ]
        }

        instructions_file = self.data_dir / "clpsych_instructions.json"
        with open(instructions_file, 'w') as f:
            json.dump(instructions, f, indent=2)

        logger.info(f"CLPsych acquisition instructions saved to {instructions_file}")
        return pd.DataFrame()

    def preprocess_for_training(self, df: pd.DataFrame) -> Tuple[Dataset, Dataset, Dataset]:
        """
        Preprocess combined datasets for crisis detection training
        Returns train, validation, test datasets
        """
        logger.info("Preprocessing data for training...")

        # Basic text cleaning
        df['content'] = df['content'].apply(self._clean_text)

        # Remove empty or very short texts
        df = df[df['content'].str.len() > 10].copy()

        # Balance dataset (important for crisis detection)
        crisis_samples = df[df['is_crisis'] == 1]
        non_crisis_samples = df[df['is_crisis'] == 0]

        # Ensure we have enough crisis samples
        if len(crisis_samples) < len(non_crisis_samples) * 0.3:
            logger.warning(f"Low crisis samples: {len(crisis_samples)} crisis, {len(non_crisis_samples)} non-crisis")

        # Sample balanced dataset
        min_samples = min(len(crisis_samples), len(non_crisis_samples))
        balanced_df = pd.concat([
            crisis_samples.sample(n=min_samples, random_state=42),
            non_crisis_samples.sample(n=min_samples, random_state=42)
        ]).shuffle(random_state=42).reset_index(drop=True)

        # Split data
        train_df, temp_df = train_test_split(
            balanced_df, test_size=0.3, random_state=42, stratify=balanced_df['is_crisis']
        )
        val_df, test_df = train_test_split(
            temp_df, test_size=0.5, random_state=42, stratify=temp_df['is_crisis']
        )

        # Convert to Hugging Face datasets
        train_dataset = Dataset.from_pandas(train_df[['content', 'is_crisis']])
        val_dataset = Dataset.from_pandas(val_df[['content', 'is_crisis']])
        test_dataset = Dataset.from_pandas(test_df[['content', 'is_crisis']])

        # Save processed data
        train_dataset.save_to_disk(self.processed_data_dir / "train")
        val_dataset.save_to_disk(self.processed_data_dir / "validation")
        test_dataset.save_to_disk(self.processed_data_dir / "test")

        logger.info(f"Data preprocessing complete:")
        logger.info(f"  Train: {len(train_dataset)} samples")
        logger.info(f"  Validation: {len(val_dataset)} samples")
        logger.info(f"  Test: {len(test_dataset)} samples")

        return train_dataset, val_dataset, test_dataset

    def _clean_text(self, text: str) -> str:
        """Clean and normalize text for training"""
        if pd.isna(text) or not isinstance(text, str):
            return ""

        # Basic cleaning
        text = re.sub(r'http\S+|www.\S+', '[URL]', text)  # Replace URLs
        text = re.sub(r'\@\w+', '[USER]', text)  # Replace usernames
        text = re.sub(r'#\w+', '[HASHTAG]', text)  # Replace hashtags
        text = re.sub(r'\s+', ' ', text)  # Normalize whitespace
        text = text.strip()

        return text

    def get_dataset_statistics(self, df: pd.DataFrame) -> Dict:
        """Get comprehensive dataset statistics"""
        stats = {
            'total_samples': len(df),
            'crisis_samples': df['is_crisis'].sum(),
            'non_crisis_samples': (df['is_crisis'] == 0).sum(),
            'crisis_percentage': (df['is_crisis'].sum() / len(df)) * 100,
            'average_text_length': df['content'].str.len().mean(),
            'sources': df['source'].value_counts().to_dict(),
            'acquisition_date': datetime.now().isoformat()
        }

        return stats

# Example usage and testing
if __name__ == "__main__":
    import numpy as np

    # Initialize data acquisition
    data_acq = ClinicalDataAcquisition()

    logger.info("Starting data acquisition process...")

    # Acquire datasets
    reddit_df = data_acq.acquire_reddit_mental_health_dataset()
    synthetic_df = data_acq.create_synthetic_crisis_dataset(size=500)

    # Combine datasets
    if not reddit_df.empty and not synthetic_df.empty:
        combined_df = pd.concat([reddit_df, synthetic_df], ignore_index=True)
    elif not synthetic_df.empty:
        combined_df = synthetic_df
    else:
        logger.error("No data acquired successfully")
        exit(1)

    # Get statistics
    stats = data_acq.get_dataset_statistics(combined_df)
    logger.info(f"Dataset statistics: {stats}")

    # Preprocess for training
    train_dataset, val_dataset, test_dataset = data_acq.preprocess_for_training(combined_df)

    logger.info("Data acquisition and preprocessing completed successfully!")