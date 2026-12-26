#!/usr/bin/env bash
# Usage: ./stage_day.sh <1-5>   -> stages that day's files and prints the suggested commit message.
# Run it on 5 different days, then:  git commit -m "<message>"  &&  git push
set -e
case "$1" in
 1) FILES="README.md .gitignore requirements.txt data/"
    MSG="Day 1: add dataset, brief questions and project scaffold";;
 2) FILES="sql/01_clean.sql analysis/run_sql.py outputs/dq_log.csv"
    MSG="Day 2: data cleaning pipeline (UTC to IST, dedupe, city fix, test and refund handling) with before/after counts";;
 3) FILES="sql/02_answers.sql analysis/verify_pandas.py outputs/answers.json outputs/m2_*.csv outputs/chart_city_night_cm.png outputs/chart_cm_by_hour.png outputs/orders_final.csv.gz"
    MSG="Day 3: 12 answers in SQL, pandas cross-check, unit economics by hour band and city";;
 4) FILES="analysis/experiment_and_margin.py outputs/experiment_results.json outputs/m4_weekly_lift.csv outputs/chart_weekly_lift.png analysis/bonus.py outputs/bonus_* outputs/scenario_paid_fee.json outputs/chart_scenarios.png outputs/chart_retention.png"
    MSG="Day 4: experiment readout and robustness, scenarios, retention, promo and on-time analysis";;
 5) FILES="app.py docs/ stage_day.sh"
    MSG="Day 5: Streamlit dashboard, report, CFO memo";;
 *) echo "usage: $0 1-5"; exit 1;;
esac
git add $FILES
echo "Staged. Commit with:"; echo "  git commit -m \"$MSG\""
