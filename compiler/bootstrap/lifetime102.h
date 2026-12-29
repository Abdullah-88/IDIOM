#ifndef IDIOM_EXPORT102_H
#define IDIOM_EXPORT102_H
#include <stdint.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
/* Standalone ILT1 export. Parse canonical, explicitly typed declarations.
   Never publish a contract until every alternative has been validated. */
struct name102 { char name[64]; uint64_t type; int used; };
static int match102(const char **s,const char *word){
    size_t n=strlen(word);
    if(strncmp(*s,word,n))return 0;
    *s+=n;
    return 1;
}
static int id102(const char **s,char *out){
    size_t n=strspn(*s,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_");
    if(!n||n>63||**s=='_'||(**s>='0'&&**s<='9'))return 0;
    memcpy(out,*s,n);out[n]=0;*s+=n;
    return 1;
}
static int lookup102(struct name102 *v,int n,const char *key){
    for(int i=0;i<n;i++)if(!strcmp(v[i].name,key))return i;
    return -1;
}
static int decl102(const char **s,struct name102 *v,int n,struct name102 *types,int nt){
    char type[64];
    if(n>=64||!id102(s,v[n].name)||lookup102(v,n,v[n].name)>=0||
       !match102(s," of type borrowed ")||!id102(s,type))return 0;
    int k=lookup102(types,nt,type);
    if(k<0)return 0;
    v[n].type=types[k].type;
    types[k].used=1;
    return 1;
}
static int export_lifetime102(int argc,char **argv){
    if(argc<5||argc>68){fprintf(stderr,"usage: idiom export-lifetime SOURCE HEADER TYPE=ID ...\n");return 2;}
    struct name102 types[64]={0},fields[64]={0},params[64]={0};
    int nt=argc-4,n=0,w=0,rows=1;
    unsigned char bytes[8+8*64+128]={'I','L','T','1'};
    char buf[65538],module[64],routine[64],result[64],predicate[64]="0";
    const char *s=buf;
    FILE *in=fopen(argv[2],"rb");
    if(!in){perror(argv[2]);return 1;}
    size_t len=fread(buf,1,sizeof buf-1,in);
    int failed=ferror(in);
    fclose(in);
#define REQUIRE102(x) do{if(!(x))goto invalid;}while(0)
#define LIT102(x) REQUIRE102(match102(&s,x))
    REQUIRE102(!failed&&len<=65536&&!memchr(buf,0,len));
    if(!len||buf[len-1]!='\n')buf[len++]='\n';
    buf[len]=0;
    for(int i=0;i<nt;i++){
        const char *spec=argv[i+4];
        REQUIRE102(id102(&spec,types[i].name)&&lookup102(types,i,types[i].name)<0&&
                   match102(&spec,"=")&&*spec>='0'&&*spec<='9');
        char *end;
        errno=0;
        types[i].type=strtoull(spec,&end,0);
        REQUIRE102(!errno&&!*end&&types[i].type);
        for(int j=0;j<i;j++)REQUIRE102(types[i].type!=types[j].type);
    }
    LIT102("module ");REQUIRE102(id102(&s,module));LIT102(" contains\n    export ");
    REQUIRE102(id102(&s,routine)&&strcmp(routine,"main"));
    LIT102("\n    blueprint ");REQUIRE102(id102(&s,result));LIT102(" defines\n");
    while(match102(&s,"        property ")){
        REQUIRE102(decl102(&s,fields,w,types,nt));w++;LIT102("\n");
    }
    for(int j=0;j<nt;j++)types[j].used=0;
    LIT102("    routine ");LIT102(routine);LIT102(" of type calculation taking ");
    do{
        REQUIRE102(decl102(&s,params,n,types,nt));
        for(int j=0;j<8;j++)bytes[8+n*8+j]=(unsigned char)(params[n].type>>(56-8*j));
        n++;
    }while(match102(&s," and "));
    REQUIRE102(w>0&&w<=n);
    for(int j=0;j<nt;j++)REQUIRE102(types[j].used);
    LIT102(" giving back ");LIT102(result);LIT102(" implements\n");
    if(match102(&s,"        if number of arguments ")){
        const char *words[]={"at least ","at most ","greater than ","less than ","is not ","is "};
        const char *ops[]={">=","<=",">","<","!=","=="};
        int k=0;
        while(k<6&&!match102(&s,words[k]))k++;
        size_t digits=strspn(s,"0123456789");
        REQUIRE102(k<6&&digits&&digits<=9&&(digits==1||*s!='0'));
        snprintf(predicate,sizeof predicate,"argc %s %.*s ? 0 : 1",ops[k],(int)digits,s);
        s+=digits;LIT102(" then\n");rows=2;
    }
    bytes[4]=n;bytes[5]=w;bytes[6]=rows;
    for(int r=0;r<rows;r++){
        int seen[64]={0},taken[64]={0};
        if(r)LIT102("        otherwise\n");
        if(rows==2)LIT102("    ");
        LIT102("        give back build ");LIT102(result);LIT102(" providing\n");
        for(int j=0;j<w;j++){
            char label[64],origin[64];
            if(rows==2)LIT102("    ");
            LIT102("            ");REQUIRE102(id102(&s,label));LIT102(" as ");
            REQUIRE102(id102(&s,origin));LIT102("\n");
            int f=lookup102(fields,w,label),p=lookup102(params,n,origin);
            REQUIRE102(f>=0&&p>=0&&!seen[f]&&!taken[p]&&fields[f].type==params[p].type);
            seen[f]=taken[p]=1;bytes[8+8*n+r*w+f]=p;
        }
    }
    REQUIRE102(!*s);
    int fd=open(argv[3],O_WRONLY|O_CREAT|O_EXCL,0666);
    if(fd<0){perror(argv[3]);return 1;}
    FILE *out=fdopen(fd,"w");
    if(!out){close(fd);unlink(argv[3]);return 1;}
    fprintf(out,"#pragma once\n#include \"lifetime100.h\"\nstatic inline idiom_rabi_status idiom_borrow_%s_%s(size_t argc, const idiom_rabi_arg *args,\n        size_t count,struct choice99 *out,size_t width){\n    static const unsigned char table[]={ ",module,routine);
    for(int i=0;i<8+8*n+w*rows;i++)fprintf(out,"%s%u",i?",":"",(unsigned)bytes[i]);
    fprintf(out," };\n    (void)argc;\n    return acquire100(table,sizeof table,%s,args,count,out,width);\n}\n",predicate);
    failed=ferror(out);
    if(fclose(out)||failed){unlink(argv[3]);return 1;}
    return 0;
invalid:{
    int line=1,col=1;
    for(const char *p=buf;p<s;p++)if(*p=='\n'){line++;col=1;}else col++;
    fprintf(stderr,"IDIOM-S1|E6B-EXPORT102|%d|%d\n",line,col);
    return 1;
}
#undef REQUIRE102
#undef LIT102
}
#endif
