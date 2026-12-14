import duckdb
import yaml

DB = "warehouse.duckdb"
VARS = yaml.safe_load(open("dbt/dbt_project.yml"))["vars"]
REF = VARS["reference_date"]
START = VARS["analysis_start_date"]


def run(sql):
    con = duckdb.connect(DB, read_only=True)
    try:
        return con.sql(sql).fetchone()
    finally:
        con.close()


MART_SQL = """
    select count(*), count(*) filter (where has_pc_followup_7d)
    from main.fct_encounters
    where is_er_visit and is_followup_window_complete and is_medicare_on_date
"""

INDEPENDENT_SQL = f"""
    with enc as (
        select encounter_id, patient_id, encounter_class, encounter_date
        from main.stg_encounters
        where encounter_date between date '{START}' and date '{REF}'
    ),
    medicare as (
        select t.patient_id, t.coverage_start_date, t.coverage_end_date
        from main.stg_payer_transitions t
        join main.stg_payers p on t.payer_id = p.payer_id
        where p.payer_name in ('Medicare', 'Dual Eligible')
    ),
    er as (
        select e.encounter_id, e.patient_id, e.encounter_date
        from enc e
        join medicare m
          on  e.patient_id = m.patient_id
          and e.encounter_date >= m.coverage_start_date
          and e.encounter_date <  m.coverage_end_date
        where e.encounter_class = 'emergency'
          and e.encounter_date <= date '{REF}' - 7
    ),
    followed_up as (
        select distinct er.encounter_id
        from er
        join enc pc
          on  pc.patient_id = er.patient_id
          and pc.encounter_class in ('wellness', 'ambulatory')
          and pc.encounter_date between er.encounter_date + 1
                                    and er.encounter_date + 7
    )
    select (select count(*) from er), (select count(*) from followed_up)
"""


def test_er_followup_7d_reconciles():
    mart = run(MART_SQL)
    independent = run(INDEPENDENT_SQL)
    assert mart == independent, f"mart={mart} independent={independent}"