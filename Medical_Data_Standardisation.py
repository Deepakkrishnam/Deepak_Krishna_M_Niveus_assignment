import json
from pathlib import Path
import pandas as pd
import re
from difflib import get_close_matches
import sqlite3
import hashlib

# CONFIGURATIONS
# This Are Configurable Reference Ranges & Outlier Bounds (FR-3)
reference_ranges = {
    "Hemoglobin": {
        "unit": "g/dL",
        "min": 12.0,
        "max": 17.0,
        "outlier_min": 2.0,
        "outlier_max": 25.0
    },
    "Total Leucocyte Count": {
        "unit": "cells/cu.mm",
        "min": 4000,
        "max": 11000,
        "outlier_min": 100,
        "outlier_max": 100000
    },
    "Platelet Count": {
        "unit": "cells/cu.mm",
        "min": 150000,
        "max": 450000,
        "outlier_min": 10000,
        "outlier_max": 2000000
    },
    "RBC Count": {
        "unit": "million/cu.mm",
        "min": 4.0,
        "max": 6.0,
        "outlier_min": 0.5,
        "outlier_max": 10.0
    },
    "Sodium": {
        "unit": "mmol/L",
        "min": 135,
        "max": 145,
        "outlier_min": 80,
        "outlier_max": 200
    },
    "Potassium": {
        "unit": "mmol/L",
        "min": 3.5,
        "max": 5.2,
        "outlier_min": 1.0,
        "outlier_max": 10.0
    },
    "Chloride": {
        "unit": "mmol/L",
        "min": 96,
        "max": 106,
        "outlier_min": 50,
        "outlier_max": 160
    },
    "Serum Creatinine": {
        "unit": "mg/dL",
        "min": 0.6,
        "max": 1.3,
        "outlier_min": 0.1,
        "outlier_max": 25.0
    },
    "Blood Urea": {
        "unit": "mg/dL",
        "min": 7,
        "max": 20,
        "outlier_min": 1,
        "outlier_max": 300
    },
    "Albumin": {
        "unit": "g/dL",
        "min": 3.4,
        "max": 5.4,
        "outlier_min": 0.5,
        "outlier_max": 10.0
    },
    "Globulin": {
        "unit": "g/dL",
        "min": 2.0,
        "max": 3.5,
        "outlier_min": 0.2,
        "outlier_max": 10.0
    },
    "Alkaline Phosphatase": {
        "unit": "U/L",
        "min": 44,
        "max": 147,
        "outlier_min": 5,
        "outlier_max": 2000
    },
    "ALT": {
        "unit": "U/L",
        "min": 7,
        "max": 56,
        "outlier_min": 1,
        "outlier_max": 5000
    },
    "AST": {
        "unit": "U/L",
        "min": 10,
        "max": 40,
        "outlier_min": 1,
        "outlier_max": 5000
    }
}

# Configurable Duplicate Detection
duplicate_fields = {
    "discharge_summary": [
        "admission_date",
        "discharge_date",
        "diagnosis",
        "brief_history"
    ],
    "lab_report": [
        "patient_name",
        "report_date",
        "hospital_name"
    ]
}

# Configurable Schema Mapping
schema_config = {
    "discharge_summary": {
        "patient_name": ["patientName", "patient_name", "PatientName"],
        "age": ["age", "patientAge", "patient_age"],
        "gender": ["gender", "sex", "patientGender"],
        "admission_date": ["admissionDate", "admission_date", "dateOfAdmission"],
        "discharge_date": ["dischargeDate", "discharge_date", "dateOfDischarge"],
        "hospital_name": ["hospitalName", "hospital_name", "hospital"],
        "diagnosis": ["diagnosis", "finalDiagnosis", "final_diagnosis"],
        "brief_history": ["briefHistory", "brief_history", "clinicalHistory"]
    },
    "lab_report": {
        "patient_name": ["patient_name", "patientName", "PatientName"],
        "age": ["age", "patientAge", "patient_age"],
        "gender": ["gender", "sex", "patientGender"],
        "report_date": ["reports_date", "reportDate", "report_date", "date"],
        "hospital_name": ["lab_or_hospital_name", "hospitalName", "hospital_name", "labName"]
    }
}

# Test Name Mapping
test_name_config = {
    "Hemoglobin": ["hemoglobin", "haemoglobin", "aemoglobin", "hb", "hgb"],
    "Total Leucocyte Count": [
        "total leucocyte count", "total leukocyte count",
        "total leucocyte count (tlc)", "tlc", "wbc count", "total wbc count"
    ],
    "Platelet Count": ["platelet count", "platelets", "plt"],
    "RBC Count": ["rbc count", "red blood cell count", "rbc"],
    "Sodium": ["sodium", "sodium (na+)", "na+"],
    "Potassium": ["potassium", "potassium (k+)", "k+"],
    "Chloride": ["chloride", "chloride (cl-)", "chloride (ci-)"],
    "Serum Creatinine": ["serum creatinine", "creatinine", "sr creatinine"],
    "Blood Urea": ["blood urea", "urea"],
    "Albumin": ["albumin"],
    "Globulin": ["globulin", "globulin (calculated)"],
    "Alkaline Phosphatase": ["alkaline phosphatase", "alkaline phosphatase (alp)", "alp"],
    "ALT": ["alanine aminotransferase", "alanine aminotransferase(alt/sgpt)", "alt", "sgpt"],
    "AST": ["aspartate aminotransferase", "aspartate aminotransferase(ast/sgot)", "ast", "sgot"]
}

# Canonical Units & Conversions
unit_config = {
    "Hemoglobin": {
        "canonical_unit": "g/dL",
        "aliases": {"g/dl": 1, "gm/dl": 1, "g/l": 0.1}
    },
    "Platelet Count": {
        "canonical_unit": "cells/cu.mm",
        "aliases": {
            "cells/cu.mm": 1, "cell/cu.mm": 1, "cells/cumm": 1,
            "lac/cmm": 100000, "lakh/cumm": 100000
        }
    },
    "RBC Count": {
        "canonical_unit": "million/cu.mm",
        "aliases": {"million/cu.mm": 1, "mil/cu.mm": 1, "million/cumm": 1}
    },
    "Sodium": {
        "canonical_unit": "mmol/L",
        "aliases": {"mmol/l": 1, "meq/l": 1}
    },
    "Potassium": {
        "canonical_unit": "mmol/L",
        "aliases": {"mmol/l": 1, "meq/l": 1}
    },
    "Chloride": {
        "canonical_unit": "mmol/L",
        "aliases": {"mmol/l": 1, "meq/l": 1}
    },
    "Serum Creatinine": {
        "canonical_unit": "mg/dL",
        "aliases": {"mg/dl": 1, "mg/l": 0.1}
    }
}

# Medicine Mapping
medicine_config = {
    "dolo 650": "Paracetamol",
    "pcm": "Paracetamol",
    "paracetamol": "Paracetamol",
    "pan 40": "Pantoprazole",
    "pantop": "Pantoprazole",
    "pan d": "Pantoprazole + Domperidone",
    "emeset": "Ondansetron",
    "duphalac": "Lactulose",
    "vizylac": "Probiotic",
    "diclomol": "Diclofenac + Paracetamol"
}

# FR-1: INGESTION & DEDUPLICATION (WITH ERROR LOGGING)

folder = Path(r"D:\\test_niveus\\jason_files")  
all_data = []
error_logs = []  # Dead-letter queue for FR-4.2

for file_path in folder.glob("*.json"):
    try:
        with file_path.open("r", encoding="utf-8") as file:
            file_content = json.load(file)

        all_data.append({
            "source_file": file_path.name,
            "data": file_content
        })
        print(f"Successfully ingested: {file_path.name}")

    except json.JSONDecodeError as e:
        error_msg = f"Skipped invalid JSON: {file_path.name} - Error: {str(e)}"
        print(error_msg)
        error_logs.append({
            "source_file": file_path.name,
            "stage": "Ingestion",
            "error_type": "JSONDecodeError",
            "details": str(e)
        })

    except Exception as error:
        error_msg = f"Error reading {file_path.name}: {error}"
        print(error_msg)
        error_logs.append({
            "source_file": file_path.name,
            "stage": "Ingestion",
            "error_type": type(error).__name__,
            "details": str(error)
        })

print(f"Total files ingested: {len(all_data)}")

# SCHEMA MAPPING & ROW EXTRACTION

def get_value(data, possible_fields):
    for field in possible_fields:
        if field in data:
            value = data.get(field)
            if value is not None:
                return value
    return ""

def normalize_value(value):
    return str(value).strip().lower()

rows = []

for file_record in all_data:
    source_file = file_record["source_file"]
    raw_json = file_record["data"]
    trace_id = raw_json.get("traceId")

    response_details = (
        raw_json.get("data", {}).get("responseDetails", [])
        if isinstance(raw_json.get("data"), dict)
        else []
    )

    for detail in response_details:
        classifier = detail.get("classifier")
        report_data = detail.get("data", {})

        if not isinstance(report_data, dict):
            continue

        if classifier not in schema_config:
            print(f"Unknown report type skipped: {classifier} in {source_file}")
            error_logs.append({
                "source_file": source_file,
                "stage": "Schema Mapping",
                "error_type": "UnknownClassifier",
                "details": f"Classifier '{classifier}' not in schema configuration."
            })
            continue

        source_data = report_data.get("basic_info", {}) if classifier == "lab_report" else report_data
        mapping = schema_config[classifier]

        row = {
            "source_file": source_file,
            "traceId": trace_id,
            "classifier": classifier,
            "full_json": json.dumps(raw_json),  # Stored as JSON string for Audit Trail (FR-4.3)
            "report_data": report_data
        }

        for standard_field, possible_fields in mapping.items():
            value = get_value(source_data, possible_fields)
            row[standard_field] = normalize_value(value)

        rows.append(row)

df = pd.DataFrame(rows)

# DEDUPLICATION

cleaned_groups = []

if not df.empty:
    for classifier, fields in duplicate_fields.items():
        report_df = df[df["classifier"] == classifier].copy()
        if report_df.empty:
            continue

        for field in fields:
            if field not in report_df.columns:
                report_df[field] = ""

        before_count = len(report_df)
        report_df = report_df.drop_duplicates(subset=fields, keep="first")
        removed_count = before_count - len(report_df)

        print(f"{classifier}: {before_count} reports, {removed_count} duplicates removed")
        cleaned_groups.append(report_df)

    if cleaned_groups:
        df_clean = pd.concat(cleaned_groups, ignore_index=True)
    else:
        df_clean = pd.DataFrame()

    print("\nFinal result")
    print(f"Total reports: {len(df)}")
    print(f"Unique reports: {len(df_clean)}")
    print(f"Duplicates removed: {len(df) - len(df_clean)}")
else:
    df_clean = pd.DataFrame()
    print("No clinical details found.")

# FR-2 & FR-3: DATA STANDARDISATION & ANALYTICS VALIDATION


def clean_text(value):
    return str(value or "").strip().lower()

def normalize_test_name(test_name):
    cleaned_name = clean_text(test_name)
    if not cleaned_name:
        return ""

    for canonical_name, variants in test_name_config.items():
        if cleaned_name == canonical_name.lower():
            return canonical_name
        if cleaned_name in [variant.lower() for variant in variants]:
            return canonical_name

    all_variants = {}
    for canonical_name, variants in test_name_config.items():
        all_variants[canonical_name.lower()] = canonical_name
        for variant in variants:
            all_variants[variant.lower()] = canonical_name

    match = get_close_matches(cleaned_name, all_variants.keys(), n=1, cutoff=0.70)
    if match:
        return all_variants[match[0]]

    return str(test_name).strip()

def extract_numeric_value(value):
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return value

    text = str(value).strip().replace(",", "")
    if not text:
        return None

    numbers = re.findall(r"-?\d+(?:\.\d+)?", text)
    if len(numbers) == 0:
        return None

    converted_numbers = []
    for number in numbers:
        numeric_value = float(number)
        if numeric_value.is_integer():
            numeric_value = int(numeric_value)
        converted_numbers.append(numeric_value)

    if len(converted_numbers) == 1:
        return converted_numbers[0]

    return converted_numbers

def harmonize_unit(test_name, result, unit):
    unit_text = clean_text(unit)
    if test_name not in unit_config:
        return result, str(unit or "").strip()

    config = unit_config[test_name]
    canonical_unit = config["canonical_unit"]
    aliases = config["aliases"]

    if unit_text not in aliases:
        return result, canonical_unit

    conversion_factor = aliases[unit_text]
    if isinstance(result, (int, float)):
        result = result * conversion_factor

    return result, canonical_unit

# FR-3 VALIDATION LOGIC
def evaluate_analytics_flag(test_name, numeric_result, raw_result):
    """
    Evaluates analytics classification:
    FR-3.1: Range Validation (Above/Below Range)
    FR-3.2: Outlier Detection (Extreme/Physiologically Implausible)
    FR-3.3: Analytics Classification Populated
    FR-3.4: Incorrect/Non-numeric Value Flagging
    """
    # FR-3.4: Flag non-numeric or contradictory/compound numeric values
    if numeric_result is None or isinstance(numeric_result, list):
        return "Invalid"

    if test_name not in reference_ranges:
        return "Within Range"  # Default if range not configured

    ref = reference_ranges[test_name]
    val = float(numeric_result)

    # FR-3.2: Outlier Detection
    if val < ref["outlier_min"] or val > ref["outlier_max"]:
        return "Outlier"

    # FR-3.1: Range Validation
    if val < ref["min"]:
        return "Below Range"
    elif val > ref["max"]:
        return "Above Range"

    return "Within Range"


def normalize_gender(gender):
    gender_text = clean_text(gender)
    gender_mapping = {
        "m": "Male", "male": "Male", "man": "Male",
        "f": "Female", "female": "Female", "woman": "Female",
        "o": "Other", "other": "Other"
    }
    return gender_mapping.get(gender_text, str(gender or "").strip())

def normalize_date(date_value):
    if date_value is None:
        return ""
    date_text = str(date_value).strip()
    if not date_text or date_text.lower() in {"none", "dd/mm/yyyy", "n/a"}:
        return ""
    parsed_date = pd.to_datetime(date_text, dayfirst=True, errors="coerce")
    if pd.isna(parsed_date):
        return date_text
    return parsed_date.strftime("%Y-%m-%d")

def normalize_age(age_value):
    age_text = str(age_value or "").strip().upper()
    if not age_text:
        return {"years": None, "months": None, "days": None}

    years_match = re.search(r"(\d+)\s*Y", age_text)
    months_match = re.search(r"(\d+)\s*M", age_text)
    days_match = re.search(r"(\d+)\s*D", age_text)

    if not years_match and age_text.isdigit():
        return {"years": int(age_text), "months": 0, "days": 0}

    return {
        "years": int(years_match.group(1)) if years_match else None,
        "months": int(months_match.group(1)) if months_match else None,
        "days": int(days_match.group(1)) if days_match else None
    }

def normalize_medicine_name(medicine_name):
    medicine_text = clean_text(medicine_name)
    medicine_text = re.sub(
        r"^(tab\.?|tablet|cap\.?|capsule|inj\.?|injection|syp\.?|syrup)\s*",
        "",
        medicine_text
    )
    for brand_name, generic_name in medicine_config.items():
        if brand_name in medicine_text:
            return generic_name
    return str(medicine_name or "").strip()


# PROCESS LAB TESTS WITH FR-3 VALIDATION
standardized_tests = []

for _, report_row in df_clean.iterrows():
    if report_row["classifier"] != "lab_report":
        continue

    report_data = report_row["report_data"]
    report_details = report_data.get("report_details", [])

    for test in report_details:
        original_test_name = test.get("test_name", "")
        canonical_test_name = normalize_test_name(original_test_name)

        original_result = test.get("result")
        numeric_result = extract_numeric_value(original_result)
        original_unit = test.get("unit", "")

        converted_result, canonical_unit = harmonize_unit(
            canonical_test_name,
            numeric_result,
            original_unit
        )

        # FR-3: Evaluate Range, Outlier, and Invalid flags
        analytics_flag = evaluate_analytics_flag(
            canonical_test_name,
            converted_result,
            original_result
        )

        standardized_tests.append({
            "source_file": report_row["source_file"],
            "traceId": report_row["traceId"],
            "Test_Name": canonical_test_name,
            "Test_Name_Result": str(converted_result if converted_result is not None else original_result),
            "Test_Name_Range": test.get("range", ""),
            "Test_Name_Unit": canonical_unit,
            "Test_Name_Analytics": analytics_flag,
            "raw_json": report_row["full_json"]  # FR-4.3: Audit Trail retention
        })

# Canonical 5-Column Schema Frame 
test_columns = [
    "source_file",
    "traceId",
    "Test_Name",
    "Test_Name_Result",
    "Test_Name_Range",
    "Test_Name_Unit",
    "Test_Name_Analytics",
    "raw_json"
]

tests_df = pd.DataFrame(standardized_tests, columns=test_columns)

print("\nStandardized lab tests with FR-3 analytics flags:")
print(tests_df.head(20))


# PROCESS DEMOGRAPHICS
if not df_clean.empty:
    df_clean["normalized_gender"] = df_clean["gender"].apply(normalize_gender)
    df_clean["normalized_age"] = df_clean["age"].apply(normalize_age).astype(str)

    def get_normalized_report_date(row):
        if row["classifier"] == "lab_report":
            return normalize_date(row.get("report_date"))
        return normalize_date(row.get("discharge_date"))

    df_clean["normalized_report_date"] = df_clean.apply(get_normalized_report_date, axis=1)


# PROCESS MEDICINES
standardized_medicines = []

for _, report_row in df_clean.iterrows():
    if report_row["classifier"] != "discharge_summary":
        continue

    report_data = report_row["report_data"]
    medicines = report_data.get("dischargeMedications", [])

    for medicine in medicines:
        if not isinstance(medicine, dict):
            continue

        original_name = medicine.get("medicine", "")
        standardized_medicines.append({
            "source_file": report_row["source_file"],
            "traceId": report_row["traceId"],
            "original_medicine": original_name,
            "generic_medicine": normalize_medicine_name(original_name),
            "dose": medicine.get("dose", ""),
            "frequency": medicine.get("frequency", "")
        })

medicines_df = pd.DataFrame(standardized_medicines)

# FR-4: OUTPUT & DATABASE STORAGE

db_name = "veritas_claims.db"
conn = sqlite3.connect(db_name)
cursor = conn.cursor()

#FR-4.1: Canonical Lab Tests Table Creation & Load
cursor.execute('''
    CREATE TABLE IF NOT EXISTS canonical_claims (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_file TEXT,
        traceId TEXT,
        Test_Name TEXT,
        Test_Name_Result TEXT,
        Test_Name_Range TEXT,
        Test_Name_Unit TEXT,
        Test_Name_Analytics TEXT,
        raw_json TEXT
    )
''')

if not tests_df.empty:
    tests_df.to_sql("canonical_claims", conn, if_exists="append", index=False)
    print(f"\n[FR-4.1] Successfully loaded {len(tests_df)} test records into 'canonical_claims' table.")

#FR-4.2: Error Logging / Dead-Letter Store Table Creation & Load
cursor.execute('''
    CREATE TABLE IF NOT EXISTS error_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_file TEXT,
        stage TEXT,
        error_type TEXT,
        details TEXT,
        logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
''')

error_df = pd.DataFrame(error_logs)
if not error_df.empty:
    error_df.to_sql("error_logs", conn, if_exists="append", index=False)
    print(f"[FR-4.2] Logged {len(error_df)} failed record(s) to 'error_logs' dead-letter table.")

 #FR-4.1 & FR-4.3: Demographics & Audit Table
cursor.execute('''
    CREATE TABLE IF NOT EXISTS patient_demographics (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        source_file TEXT,
        traceId TEXT,
        classifier TEXT,
        patient_name TEXT,
        normalized_gender TEXT,
        normalized_age TEXT,
        normalized_report_date TEXT,
        full_json TEXT
    )
''')

if not df_clean.empty:
    demographics_export = df_clean[[
        "source_file", "traceId", "classifier", "patient_name",
        "normalized_gender", "normalized_age", "normalized_report_date", "full_json"
    ]]
    demographics_export.to_sql("patient_demographics", conn, if_exists="append", index=False)
    print(f"[FR-4.3] Saved {len(demographics_export)} demographics and audit records into 'patient_demographics' table.")

conn.commit()
conn.close()

print("\n=== Veritas Claims Pipeline Execution Complete ===")