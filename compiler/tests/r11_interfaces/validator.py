#!/usr/bin/env python3
"""Direct negative controls for the actual native adapter ABI verifier."""
import argparse, subprocess, json, tempfile
from pathlib import Path
p=argparse.ArgumentParser(description=__doc__);p.add_argument('profile',type=Path);p.add_argument('output',type=Path);a=p.parse_args();root=Path(__file__).resolve().parents[2];a.output.mkdir(parents=True,exist_ok=True)
# Test-only translation unit: preserve all adapter code, rename only its CLI entry.
original=(root/'bootstrap/adapter.c').read_text();needle='int main(int argc,char **argv) {';assert original.count(needle)==1
harness=r'''
static int checks=0,failed=0;
static void expect(const char *n,bool yes){checks++;if(!yes)failed++;printf("%s %s\n",yes?"PASS":"FAIL",n);}
int main(void){
    E3NRoutine r={.identity="value",.result=1,.params={1,3},.np=2};
    const char *p=e3n_header("int64_t idiom_r_value(int64_t n, const char * s);\n",&r);
    expect("matching prototype",p&&*p==';');
    p=e3n_header("int64_t idiom_r_value(int64_t n, const char * s) {\n",&r);
    expect("matching definition",p&&*p=='{');
    expect("incorrect result",!e3n_header("bool idiom_r_value(int64_t n, const char * s);\n",&r));
    expect("incorrect parameter",!e3n_header("int64_t idiom_r_value(bool n, const char * s);\n",&r));
    expect("incorrect arity",!e3n_header("int64_t idiom_r_value(int64_t n);\n",&r));
    expect("incorrect identity",!e3n_header("int64_t idiom_r_values(int64_t n, const char * s);\n",&r));
    E3NRecord *rec=&e3n_records[0];e3n_nrecords=1;
    strcpy(rec->identity,"Detail");strcpy(rec->ctype,"idiom_record_Detail");strcpy(rec->list_c,"idiom_list_rec_Detail");rec->nf=2;strcpy(rec->fields[0].name,"code");rec->fields[0].type=1;strcpy(rec->fields[1].name,"notes");rec->fields[1].type=6;
    E3NLayout l={0};
    const char *good="typedef struct {\n    int64_t f_code;\n    idiom_list_str f_notes;\n} idiom_record_Detail;\ntypedef struct { idiom_record_Detail *data; size_t len; size_t cap; } idiom_list_rec_Detail;\n";
    expect("matching acyclic record",e3n_layout(good,rec,&l));
    expect("incorrect field type",!e3n_layout("typedef struct {\n    bool f_code;\n    idiom_list_str f_notes;\n} idiom_record_Detail;\ntypedef struct { idiom_record_Detail *data; size_t len; size_t cap; } idiom_list_rec_Detail;\n",rec,&l));
    expect("incorrect field order",!e3n_layout("typedef struct {\n    idiom_list_str f_notes;\n    int64_t f_code;\n} idiom_record_Detail;\ntypedef struct { idiom_record_Detail *data; size_t len; size_t cap; } idiom_list_rec_Detail;\n",rec,&l));
    expect("incorrect list element",!e3n_layout("typedef struct {\n    int64_t f_code;\n    idiom_list_str f_notes;\n} idiom_record_Detail;\ntypedef struct { int64_t *data; size_t len; size_t cap; } idiom_list_rec_Detail;\n",rec,&l));
    rec->recursive=true;rec->fields[1].type=E3N_RECORD_LIST_BASE;
    expect("matching recursive record",e3n_layout("typedef struct idiom_record_Detail idiom_record_Detail;\ntypedef struct { idiom_record_Detail *data; size_t len; size_t cap; } idiom_list_rec_Detail;\nstruct idiom_record_Detail {\n    int64_t f_code;\n    idiom_list_rec_Detail f_notes;\n};\n",rec,&l));
    expect("missing recursive forward declaration",!e3n_layout("typedef struct { idiom_record_Detail *data; size_t len; size_t cap; } idiom_list_rec_Detail;\nstruct idiom_record_Detail {\n    int64_t f_code;\n    idiom_list_rec_Detail f_notes;\n};\n",rec,&l));
    expect("resource effect blocked",!e3n_effect_free("idiom_resource_open();\n"));
    expect("quoted runtime name ignored",e3n_effect_free("show(\"idiom_resource_open\"); /* idiom_issue_x */\n"));
    const char *opt="typedef struct {\n    int64_t f_e2internal_tag;\n    idiom_list_int f_e2internal_slot_1;\n} idiom_record_e2internal_Optional__mono__integer;\ntypedef struct { idiom_record_e2internal_Optional__mono__integer *data; size_t len; size_t cap; } idiom_list_rec_e2internal_Optional__mono__integer;\n";
    E3NRecord optional;E3NLayout ol={0};
    expect("matching scalar optional",r10_optional_layout(opt,0,&optional,&ol));
    expect("optional wrong payload",!r10_optional_layout(opt,1,&optional,&ol));
    expect("optional missing list layout",!r10_optional_layout("typedef struct {\n    int64_t f_e2internal_tag;\n    idiom_list_int f_e2internal_slot_1;\n} idiom_record_e2internal_Optional__mono__integer;\n",0,&optional,&ol));
    expect("optional wrong tag",!r10_optional_layout("typedef struct {\n    bool f_e2internal_tag;\n    idiom_list_int f_e2internal_slot_1;\n} idiom_record_e2internal_Optional__mono__integer;\ntypedef struct { idiom_record_e2internal_Optional__mono__integer *data; size_t len; size_t cap; } idiom_list_rec_e2internal_Optional__mono__integer;\n",0,&optional,&ol));
    E3NRoutine ctor;r10_optional_constructor(&ctor,0,false);
    p=e3n_header("idiom_record_e2internal_Optional__mono__integer idiom_r_e2internal_optional_present__mono__integer(idiom_list_int x);\n",&ctor);
    expect("constructor matching prototype",p&&*p==';');
    expect("constructor wrong parameter",!e3n_header("idiom_record_e2internal_Optional__mono__integer idiom_r_e2internal_optional_present__mono__integer(idiom_list_bool x);\n",&ctor));
    expect("constructor wrong result",!e3n_header("idiom_record_e2internal_Optional__mono__boolean idiom_r_e2internal_optional_present__mono__integer(idiom_list_int x);\n",&ctor));
    expect("constructor wrong family",!e3n_header("idiom_record_e2internal_Optional__mono__integer idiom_r_e2internal_optional_absent__mono__integer(idiom_list_int x);\n",&ctor));
    /* R11: nominal aggregate optional payload and recursive representation. */
    strcpy(rec->optional_c,"idiom_record_e2internal_Optional__mono__Detail");
    strcpy(rec->optional_source,"optional Detail");
    strcpy(rec->tag,"idiom_e3n_abi1_3_Lib_Detail");
    rec->recursive=false;
    const char *agg="typedef struct {\n    int64_t f_e2internal_tag;\n    idiom_list_rec_Detail f_e2internal_slot_1;\n} idiom_record_e2internal_Optional__mono__Detail;\ntypedef struct { idiom_record_e2internal_Optional__mono__Detail *data; size_t len; size_t cap; } idiom_list_rec_e2internal_Optional__mono__Detail;\n";
    E3NRecord ar;E3NLayout al={0};
    expect("aggregate optional correct layout",r10_optional_layout(agg,3,&ar,&al));
    expect("aggregate canonical module tag",!strcmp(ar.tag,"idiom_e3n_abi1_optional_3_Lib_Detail"));
    expect("aggregate wrong payload layout",!r10_optional_layout(opt,3,&ar,&al));
    expect("aggregate wrong payload list",!r10_optional_layout("typedef struct {\n    int64_t f_e2internal_tag;\n    idiom_list_int f_e2internal_slot_1;\n} idiom_record_e2internal_Optional__mono__Detail;\ntypedef struct { idiom_record_e2internal_Optional__mono__Detail *data; size_t len; size_t cap; } idiom_list_rec_e2internal_Optional__mono__Detail;\n",3,&ar,&al));
    r10_optional_constructor(&ctor,3,false);
    expect("aggregate correct constructor",e3n_header("idiom_record_e2internal_Optional__mono__Detail idiom_r_e2internal_optional_present__mono__Detail(idiom_list_rec_Detail x);\n",&ctor)!=NULL);
    expect("aggregate wrong constructor payload",!e3n_header("idiom_record_e2internal_Optional__mono__Detail idiom_r_e2internal_optional_present__mono__Detail(idiom_list_int x);\n",&ctor));
    rec->recursive=true;
    const char *rag="typedef struct idiom_record_e2internal_Optional__mono__Detail idiom_record_e2internal_Optional__mono__Detail;\ntypedef struct { idiom_record_e2internal_Optional__mono__Detail *data; size_t len; size_t cap; } idiom_list_rec_e2internal_Optional__mono__Detail;\nstruct idiom_record_e2internal_Optional__mono__Detail {\n    int64_t f_e2internal_tag;\n    idiom_list_rec_Detail f_e2internal_slot_1;\n};\n";
    expect("recursive aggregate optional layout",r10_optional_layout(rag,3,&ar,&al));
    expect("recursive optional forward required",!r10_optional_layout(strchr(rag,'\n')+1,3,&ar,&al));
    expect("recursive optional rejects acyclic representation",!r10_optional_layout(agg,3,&ar,&al));
    E3Graph *graph=calloc(1,sizeof *graph);if(!graph)return 3;
    graph->ns=1;graph->sym[0].owner=1;strcpy(graph->sym[0].name,"privateWrap");r11_private_template[0]=true;
    const char *goodhelper="idiom_r_privateWrap__mono__Detail(idiom_record_Detail x);\n";
    expect("known private specialization",r11_private_specialization(graph,1,goodhelper,strchr(goodhelper,'\n')));
    expect("foreign private specialization rejected",!r11_private_specialization(graph,0,goodhelper,strchr(goodhelper,'\n')));
    r11_private_template[0]=false;
    expect("non-template specialization rejected",!r11_private_specialization(graph,1,goodhelper,strchr(goodhelper,'\n')));
    free(graph);
    printf("%d/%d\n",checks-failed,checks);return failed!=0;
}
'''
rows=[]
with tempfile.TemporaryDirectory() as td:
    d=Path(td);src=d/'validator.c';src.write_text(original.replace(needle,'int e3n_test_cli(int argc,char **argv) {')+harness)
    for cc in ('gcc','clang'):
        exe=d/cc;args=[cc,'-std=c99','-pedantic-errors','-Wall','-Wextra','-Werror','-Wno-unused-function','-pthread','-O0','-I',str(root/'bootstrap'),'-I',str(root/'bootstrap/compiler_runtime'),'-DIDIOM_BOOTSTRAP_C="'+str(a.profile.resolve())+'"',str(src),'-o',str(exe)]
        b=subprocess.run(args,capture_output=True,text=True,timeout=180);r=subprocess.run([str(exe)],capture_output=True,text=True,timeout=30) if b.returncode==0 else None
        ok=b.returncode==0 and r.returncode==0;rows.append(dict(cc=cc,passed=ok,build=b.stderr,stdout=r.stdout if r else '',stderr=r.stderr if r else ''));print(cc,ok,rows[-1]['stdout'],b.stderr,flush=True)
(a.output/'summary.json').write_text(json.dumps(rows,indent=2)+'\n');raise SystemExit(not all(x['passed'] for x in rows))
