"""Export an allowlist of measurements. No model output, host paths or commands."""
import csv, json, sys
from collections import defaultdict
from pathlib import Path
from statistics import median

keys = 'test id variant status rc c n slots limit seconds anon ms alloc peak vm minflt tps prompt_tokens sha idle after processed generated ppl pp tg depth largest_3of3 tested_cap tokens'.split()
def write(path, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)

def main(path, dest):
    dest.mkdir(exist_ok=True, parents=True)
    if path.suffix == '.csv':
        with path.open(encoding='utf-8-sig') as f:
            data = list(csv.DictReader(f))
    else:
        data = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    data = [{k: str(r[k]) for k in keys if r.get(k) not in (None,'')} for r in data]
    groups = defaultdict(list)
    for r in data:
        if r.get('status') == 'OK' and r['test'] in ['00','02','03','06','S2']:
            groups[r['id'].rsplit('-',1)[0]].append(r)
    results = []
    for key, runs in groups.items():
        first = runs[0]
        row = dict(condition=key, success=len(runs))
        for col in ['alloc','peak','vm','minflt','tps','idle','after','processed']:
            vals = [float(x[col]) for x in runs if col in x]
            if not vals:continue
            row[col] = median(vals)
            if col in ['alloc','peak'] and first['test'] in ['02','03']:
                refs = [float(x[col]) for x in groups.get('00-'+first['variant'],[]) if col in x]
                if refs:
                    row['floor_'+col] = median(refs)
                    row['kv_est_'+col] = median(vals)-median(refs)
        results.append(row)
    write(dest/'measurements.csv',data)
    write(dest/'medians.csv',results)
    review = [r for r in data if r.get('status', 'OK') != 'OK']
    if review:
        write(dest/'review.csv', review)
    print('records',len(data),'groups',len(results))

if __name__ == '__main__':
    main(Path(sys.argv[1]),Path(sys.argv[2]))
