#!/usr/bin/env python3
"""
Improved ARINC 424 parser (vendor export format)
Features:
- Pattern matching for vendor record types
- Correct FIR/Region extraction (excludes path terminators)
- Filters out control records (HDR, EOF, VOL)
- Detailed statistics output
"""

import re
from collections import defaultdict, Counter
from pathlib import Path
from typing import List, Optional


class ArincStatsParser:
    # Path terminators that should NOT be treated as regions
    PATH_TERMINATORS = {
        'IF', 'TF', 'CF', 'DF', 'FA', 'FC', 'FD', 'FM', 'HA', 'HF',
        'HM', 'PI', 'RF', 'VA', 'VD', 'VI', 'VM', 'VR', 'CA', 'CD',
        'CI', 'CR', 'CX', 'FB', 'FE', 'FH', 'FL', 'FO', 'FP', 'FT',
        'FX', 'OB', 'OL', 'RB', 'RH', 'UT', 'UM', 'DS', 'NS', 'AF',
        'AH', 'AT', 'BC', 'CC', 'DR', 'DU', 'EA', 'EM', 'EP', 'GA',
        'GP', 'GT', 'IA', 'IB', 'IC', 'ID', 'IE', 'IP', 'LE', 'LF',
        'LM', 'LT', 'MA', 'MD', 'ME', 'MF', 'MH', 'MI', 'MS', 'PA',
        'PC', 'PD', 'PE', 'PF', 'PN', 'PT', 'PU', 'R', 'S', 'TA',
        'TC', 'TD', 'TE', 'TI', 'TO', 'TP', 'VB', 'VC', 'VF', 'VO',
        'VP', 'VS'
    }

    # Control record prefixes
    CONTROL_PREFIXES = {'HDR', 'EOF', 'VOL', 'END'}

    # Vendor pattern: S + Region(2-4 letters) + Type(2-3 letters)
    VENDOR_TYPE_PATTERN = re.compile(r'^(S[A-Z]{2,4}[A-Z]{2,3})')

    def __init__(self):
        self.stats = defaultdict(int)
        self.region_stats = Counter()
        self.total_lines = 0
        self.control_records = 0
        self.empty_lines = 0

    def identify_record_type(self, line: str) -> Optional[str]:
        line = line.strip()
        if not line:
            return None

        # Check for control records first
        if any(line.startswith(prefix) for prefix in self.CONTROL_PREFIXES):
            return 'CONTROL_RECORD'

        # Try pattern matching for vendor types
        match = self.VENDOR_TYPE_PATTERN.match(line)
        if match:
            return match.group(1)

        # Fallback: take first token if it looks like a type
        first_token = line.split()[0] if line else ''
        if len(first_token) >= 5 and first_token.isalpha():
            return first_token

        return 'UNKNOWN'

    def extract_region(self, line: str, record_type: str) -> str:
        """Extract FIR/Region code, excluding path terminators"""
        parts = line.split()
        if len(parts) < 3:
            return 'N/A'

        # Strategy: look at positions 1-5 for a valid 2-letter region code
        # that is NOT a path terminator or control word
        for i in range(1, min(6, len(parts))):
            candidate = parts[i].strip()[:2].upper()
            if (len(candidate) == 2 and
                    candidate.isalpha() and
                    candidate not in self.PATH_TERMINATORS and
                    not candidate.isdigit()):
                return candidate

        return 'N/A'

    def parse_line(self, line: str) -> bool:
        line = line.strip()
        if not line:
            self.empty_lines += 1
            return False

        self.total_lines += 1
        record_type = self.identify_record_type(line)

        if record_type == 'CONTROL_RECORD':
            self.control_records += 1
            return False

        self.stats[record_type] += 1
        region = self.extract_region(line, record_type)
        self.region_stats[region] += 1

        return True

    def parse_file(self, filepath: str) -> int:
        path = Path(filepath)
        if not path.exists():
            print(f"❌ File not found: {filepath}")
            return 0

        print(f"📄 Processing: {filepath}")
        count = 0
        with open(path, 'r', encoding='utf-8', errors='ignore') as f:
            for line in f:
                if self.parse_line(line):
                    count += 1
        return count

    def parse_files(self, filepaths: List[str]) -> int:
        total = 0
        for fp in filepaths:
            total += self.parse_file(fp)
        print(f"\n✅ Total data records processed: {total}")
        return total

    def print_stats(self):
        total_known = sum(self.stats.values())

        print("\n" + "=" * 70)
        print("📊 ARINC 424 RECORD STATISTICS")
        print("=" * 70)

        # By record type
        print(f"\n📋 By Record Type ({len(self.stats)} types):")
        print("-" * 50)
        for rtype, count in sorted(self.stats.items(), key=lambda x: -x[1]):
            pct = 100 * count / max(1, total_known)
            marker = "🔹" if rtype.startswith('S') else "❓"
            print(f"   {marker} {rtype:12s} : {count:7,} ({pct:5.2f}%)")

        # By region/FIR (filtering out likely false positives)
        print(f"\n🌍 By Region/FIR (top 15):")
        print("-" * 50)
        # Sort by count, prioritize alphabetic codes
        valid_regions = [(r, c) for r, c in self.region_stats.items()
                         if r not in ('N/A', '') and r.isalpha() and len(r) == 2]
        valid_regions.sort(key=lambda x: -x[1])

        for region, count in valid_regions[:15]:
            print(f"   {region:6s} : {count:7,}")

        # Summary
        print(f"\n📈 Summary:")
        print(f"   Total lines read   : {self.total_lines:,}")
        print(f"   Data records       : {total_known:,}")
        print(f"   Control records    : {self.control_records:,}")
        print(f"   Empty lines        : {self.empty_lines:,}")
        print(f"   Unique types       : {len(self.stats)}")
        print("=" * 70 + "\n")


def main():
    import sys

    # Default files from your uploads
    files = [
        "KPPDARM2232507Av15.txt",
        "KPPDARM2232507Bv15.txt"
    ]

    if len(sys.argv) > 1:
        files = sys.argv[1:]

    existing = [f for f in files if Path(f).exists()]
    if not existing:
        print("⚠️  No input files found.")
        print(f"Usage: python {sys.argv[0]} file1.txt [file2.txt ...]")
        return

    parser = ArincStatsParser()
    parser.parse_files(existing)
    parser.print_stats()


if __name__ == "__main__":
    main()
    