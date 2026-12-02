import json,sys
rows=[json.loads(l) for l in open(sys.argv[1])]
ev=[r for r in rows if r['split']=='eval']
with open('rows_eval.jsonl','w') as f:
    for r in ev: f.write(json.dumps({'row_id':r['row_id'],'context':r['context'],'question_fi':r['question_fi']},ensure_ascii=False)+'\n')
print(len(ev))