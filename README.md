# Zippto Night Owl: do midnight-to-4 AM deliveries pay?

**Live dashboard:** https://zippto-night-owl-tb4pcb4uzskdm6k6deiurx.streamlit.app/

**Verdict:** nights lose INR 21.52 per order (-INR 0.63M over 8 weeks) because of fixed store cost, not unit economics. Free delivery lifts night orders +14.9% but cuts margin per user by INR 12.48, and the lift decays to zero by week 8. Night is also slower (12.5 vs 9.1 min). Recommendation: restore the fee, pause Gurugram and Hyderabad, keep Bengaluru, pilot a 2-hour window (night CM from -INR 631k to about +INR 75-83k per 8 weeks). See `docs/CFO_memo.pdf`.

| Deliverable | Where |
|---|---|
| Report (M1-M7, answer table with queries) | `docs/report.pdf` (source `docs/report.md`) |
| CFO memo, 1 page (M6) | `docs/CFO_memo.pdf` |
| Dashboard (M5) | `app.py` (Streamlit) |
| SQL (cleaning + 12 answers) | `sql/01_clean.sql`, `sql/02_answers.sql` |
| Experiment + unit economics code | `analysis/experiment_and_margin.py` |
| Bonus and robustness (scenarios, retention, power, permutation, promo, on-time) | `analysis/bonus.py` |
| Independent check of the answers | `analysis/verify_pandas.py` |

## Reproduce
```bash
pip install -r requirements.txt
python analysis/run_sql.py                  # cleans data, runs Q1-Q12, writes outputs/
python analysis/verify_pandas.py            # pandas re-computation; asserts it matches SQL
python analysis/experiment_and_margin.py    # M2 tables, M4 experiment, charts
python analysis/bonus.py                    # scenarios, retention, power, heterogeneity, promo
streamlit run app.py                        # dashboard
```

## Publish
1. `git init && git add . && git commit -m "Zippto Night Owl analysis"`; create a **public** GitHub repo and push.
2. Dashboard: on https://share.streamlit.io choose the repo, main file `app.py`. It needs `outputs/orders_final.csv.gz`, `outputs/m4_weekly_lift.csv` and `data/*.csv`, all committed here.
3. Report link: the PDF in this repo (`docs/report.pdf`) counts as a public document once the repo is public.
