"""
Utility functions for forensic data processing
"""

import re
import pandas as pd
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Union
import logging

logger = logging.getLogger(__name__)

def normalize_phone_number(number: str) -> str:
    """
    Standardize phone number format for consistent analysis
    Input: Various formats → Output: +1-555-123-4567
    """
    if pd.isna(number) or not isinstance(number, str):
        return str(number)
    
    # Remove all non-digit, non-plus characters
    cleaned = re.sub(r'[^\d+]', '', number)
    
    # Handle US numbers
    if cleaned.startswith('1') and len(cleaned) == 11:
        cleaned = '+' + cleaned
    elif len(cleaned) == 10:
        cleaned = '+1' + cleaned
    
    # Format: +1-555-123-4567
    if cleaned.startswith('+1') and len(cleaned) == 12:
        return f"{cleaned[:2]}-{cleaned[2:5]}-{cleaned[5:8]}-{cleaned[8:]}"
    
    return cleaned

def parse_timestamp(ts: Union[str, datetime], 
                   formats: List[str] = None) -> Optional[datetime]:
    """
    Robust timestamp parsing for forensic data
    Handles multiple common formats
    """
    if pd.isna(ts):
        return None
    
    if isinstance(ts, datetime):
        return ts
    
    if formats is None:
        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y/%m/%d %H:%M:%S",
            "%d-%m-%Y %H:%M:%S",
            "%m/%d/%Y %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%d %H:%M:%S.%f",
        ]
    
    for fmt in formats:
        try:
            return datetime.strptime(str(ts).strip(), fmt)
        except ValueError:
            continue
    
    # Fallback: let pandas try
    try:
        return pd.to_datetime(ts)
    except:
        logger.warning(f"Could not parse timestamp: {ts}")
        return None

def calculate_call_statistics(df: pd.DataFrame) -> Dict:
    """
    Generate statistical summary for telecom dataset
    """
    stats = {}
    
    if 'duration_seconds' in df.columns:
        durations = pd.to_numeric(df['duration_seconds'], errors='coerce').dropna()
        if len(durations) > 0:
            stats['call_duration'] = {
                'total_calls': len(durations),
                'completed_calls': len(durations[durations > 0]),
                'avg_duration_sec': durations[durations > 0].mean(),
                'max_duration_sec': durations.max(),
                'total_talk_time_min': durations.sum() / 60
            }
    
    if 'call_timestamp' in df.columns:
        timestamps = df['call_timestamp'].dropna()
        if len(timestamps) > 0:
            parsed = [parse_timestamp(ts) for ts in timestamps]
            parsed = [t for t in parsed if t is not None]
            if parsed:
                stats['time_range'] = {
                    'earliest': min(parsed).isoformat(),
                    'latest': max(parsed).isoformat(),
                    'span_hours': (max(parsed) - min(parsed)).total_seconds() / 3600
                }
    
    if 'tower_id' in df.columns:
        stats['tower_distribution'] = df['tower_id'].value_counts().head(5).to_dict()
    
    if 'call_status' in df.columns:
        stats['status_breakdown'] = df['call_status'].value_counts().to_dict()
    
    return stats

def identify_key_entities(df: pd.DataFrame, 
                         threshold_calls: int = 5) -> Dict[str, List]:
    """
    Identify high-value entities for investigation
    """
    entities = {
        'frequent_callers': [],
        'frequent_callees': [],
        'high_traffic_towers': [],
        'suspicious_patterns': []
    }
    
    # Frequent callers
    if 'caller_number' in df.columns:
        caller_counts = df['caller_number'].value_counts()
        entities['frequent_callers'] = [
            {'number': num, 'count': count}
            for num, count in caller_counts[caller_counts >= threshold_calls].items()
        ][:10]
    
    # Frequent callees
    if 'callee_number' in df.columns:
        callee_counts = df['callee_number'].value_counts()
        entities['frequent_callees'] = [
            {'number': num, 'count': count}
            for num, count in callee_counts[callee_counts >= threshold_calls].items()
        ][:10]
    
    # High-traffic towers
    if 'tower_id' in df.columns:
        tower_counts = df['tower_id'].value_counts()
        entities['high_traffic_towers'] = [
            {'tower': tower, 'count': count}
            for tower, count in tower_counts.head(5).items()
        ]
    
    return entities

def export_findings_to_markdown(findings: Dict, output_path: str):
    """
    Export analysis findings to markdown report
    """
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("# 🔍 Sentinel AI Forensic Analysis Report\n\n")
        f.write(f"*Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n\n")
        
        for category, items in findings.items():
            f.write(f"## {category.replace('_', ' ').title()}\n\n")
            if isinstance(items, list):
                for item in items:
                    if isinstance(item, dict):
                        f.write("- " + " | ".join(f"{k}: {v}" for k, v in item.items()) + "\n")
                    else:
                        f.write(f"- {item}\n")
            f.write("\n")
    
    logger.info(f"Report exported to {output_path}")