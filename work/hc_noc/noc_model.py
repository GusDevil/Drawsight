"""Mock distribution of the Express Entry healthcare-category pool across the 37 NOCs, inland vs outland.
Anchors (data): ~10% of the 228,724-profile pool is healthcare-eligible (central 21,500); 57% of 2025 healthcare
invitees lived in Canada; 2024 ITAs: nurse aides 1,946, GPs 1,841, RNs 1,776 (IRCC year-end report);
high-wage levels from IRCC's list. Everything else is an assumption, constrained to those anchors."""
import pandas as pd, numpy as np
T = 21500
rows = [  # code, title, level(points), share of healthcare pool %, inland %, q = share of inland with 12 months Canadian work in this NOC
 ("31301","Registered nurses and registered psychiatric nurses","1.5x (+40)",15.0,50,0.75),
 ("31300","Nursing coordinators and supervisors","1.5x (+40)",1.0,55,0.80),
 ("31102","General practitioners and family physicians","2x (+70)",10.0,15,0.50),
 ("31100","Specialists in clinical and laboratory medicine","2x (+70)",1.5,15,0.50),
 ("31101","Specialists in surgery","2x (+70)",1.0,12,0.50),
 ("31110","Dentists","1.5x (+40)",5.5,15,0.50),
 ("31120","Pharmacists","1.5x (+40)",5.0,35,0.70),
 ("31202","Physiotherapists","1.5x (+40)",2.5,30,0.70),
 ("31203","Occupational therapists","1.5x (+40)",0.7,35,0.75),
 ("31200","Psychologists","1.5x (+40)",0.8,45,0.75),
 ("31112","Audiologists and speech-language pathologists","1.5x (+40)",0.5,40,0.75),
 ("32111","Dental hygienists and dental therapists","1.5x (+40)",1.0,55,0.80),
 ("31302","Nurse practitioners","2x (+70)",0.4,70,0.90),
 ("31303","Physician assistants, midwives and allied health professionals","2x (+70)",0.5,45,0.75),
 ("31103","Veterinarians","2x (+70)",1.0,20,0.70),
 ("41300","Social workers","1.3x (+20)",4.5,65,0.85),
 ("32120","Medical laboratory technologists","1.3x (+20)",2.0,35,0.75),
 ("32121","Medical radiation technologists","1.3x (+20)",0.6,40,0.75),
 ("32122","Medical sonographers","1.3x (+20)",0.6,45,0.75),
 ("32102","Paramedical occupations","1.3x (+20)",0.5,40,0.80),
 ("32103","Respiratory therapists, clinical perfusionists and cardiopulmonary technologists","1.3x (+20)",0.4,45,0.80),
 ("31121","Dietitians and nutritionists","1.3x (+20)",0.9,50,0.75),
 ("33102","Nurse aides, orderlies and patient service associates","not listed",15.0,85,0.0),
 ("42201","Social and community service workers","not listed",9.0,85,0.0),
 ("32101","Licensed practical nurses","not listed",4.5,60,0.0),
 ("41301","Therapists in counselling and related specialized therapies","not listed",2.5,75,0.0),
 ("32201","Massage therapists","not listed",2.5,80,0.0),
 ("33103","Pharmacy technical assistants and pharmacy assistants","not listed",2.0,80,0.0),
 ("33101","Medical laboratory assistants and related technical occupations","not listed",2.0,70,0.0),
 ("32124","Pharmacy technicians","not listed",1.5,65,0.0),
 ("32109","Other technical occupations in therapy and assessment","not listed",1.2,60,0.0),
 ("32129","Other medical technologists and technicians","not listed",1.2,55,0.0),
 ("31209","Other professional occupations in health diagnosing and treating","not listed",0.8,40,0.0),
 ("31111","Optometrists","not listed",0.6,30,0.0),
 ("32104","Animal health technologists and veterinary technicians","not listed",0.6,55,0.0),
 ("32123","Cardiology technologists and electrophysiological diagnostic technologists","not listed",0.4,50,0.0),
 ("31201","Chiropractors","not listed",0.3,50,0.0),
]
df = pd.DataFrame(rows, columns=["noc","title","level","share","inland_pct","q"])
assert len(df) == 37 and abs(df.share.sum() - 100) < 0.01, df.share.sum()
df["total"] = (T * df.share / 100).round(-1).astype(int)
df["inland"] = (df.total * df.inland_pct / 100).round(-1).astype(int)
df["outland"] = df.total - df.inland
df["gain"] = (df.inland * df.q).round(-1).astype(int)
inland_share = df.inland.sum() / df.total.sum()
listed = df[df.level != "not listed"]
print("total", df.total.sum(), "inland", df.inland.sum(), f"({inland_share:.0%})", "outland", df.outland.sum())
print("listed share", round(listed.share.sum(), 1), "% | listed count", len(listed), "| gainers (experience)", df.gain.sum(), f"({df.gain.sum()/df.total.sum():.1%} of pool)")
# near the cutoff: inland candidates score higher (Canadian experience/education points). Reweight by relative
# presence near 470-500: inland x1.35, outland x0.75 (calibrated so inland share near the cutoff is ~57%, IRCC's 2025 invitee share)
w_in, w_out = 1.35, 0.75
near_in = df.inland * w_in; near_out = df.outland * w_out
print("inland share near cutoff", round(near_in.sum() / (near_in.sum() + near_out.sum()), 3))
gain_near = (near_in * df.q).sum() / (near_in.sum() + near_out.sum())
print("gainers near cutoff (experience)", round(gain_near, 3), "+ job offers abroad ~0.02 ->", round(gain_near + 0.02, 3))
df["near_share"] = ((near_in + near_out) / (near_in.sum() + near_out.sum()) * 100).round(1)
df.to_csv("healthcare_pool_by_noc_mock.csv", index=False)
print(df[["noc","title","level","total","inland","outland","gain","near_share"]].to_string(index=False))
# top-3 check vs 2024 ITAs anchor (roughly equal invitee counts): near-cutoff shares
print(df.set_index("noc").loc[["33102","31102","31301"], "near_share"])
