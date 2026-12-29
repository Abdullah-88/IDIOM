/* Fixed-width strings and single-byte ordinals. No provider source or C pointers. */
typedef struct {
    char magic[8],record[64],routine[64];
    unsigned char arity,width,origin[32];
    char field[32][64],digest[65];
} Borrow94;
static bool id94(const char *name){
    const char *z=memchr(name,0,64);
    if(!z||!identifier69(name))return false;
    while(++z<name+64)if(*z)return false;
    return true;
}
static bool valid94(Borrow94 *b){
    if(memcmp(b->magic,"BORROW1",8)||!id94(b->record)||!id94(b->routine)||
       !isupper((unsigned char)*b->record)||!strcmp(b->routine,"main")||
       !b->arity||b->arity>32||!b->width||b->width>32)return false;
    bool used[32]={0};
    for(int i=0;i<32;i++){
        if(i>=b->width){
            if(b->origin[i]||memcmp(b->field[i],(char[64]){0},64))return false;
            continue;
        }
        if(!id94(b->field[i])||b->origin[i]>=b->arity)return false;
        for(int j=0;j<i;j++)if(!strcmp(b->field[i],b->field[j]))return false;
        used[b->origin[i]]=true;
    }
    for(int i=0;i<b->arity;i++)if(!used[i])return false;
    return true;
}
static bool provider94(char *src,Borrow94 *b){
    char *cur=src,*row,mod[64],params[32][64],name[64],field[64],tail[110];int end;
#define LINE94(prefix,fmt,dest) do{end=0;row=next81(&cur);if(!row||strncmp(row,prefix,strlen(prefix))||sscanf(row,prefix fmt "%n",dest,&end)!=1||!end||row[end])return false;}while(0)
    LINE94("module ","%63s contains",mod);
    if(!identifier69(mod))return false;
    LINE94("    blueprint ","%63s defines",b->record);
    while(cur&&!strncmp(cur,"        property ",17)){
        if(b->width==32)return false;
        LINE94("        property ","%63s of type borrowed FileResource",b->field[b->width]);
        b->width++;
    }
    row=next81(&cur);end=0;
    if(!row||strncmp(row,"    routine ",12)||sscanf(row," routine %63s of type calculation taking %n",b->routine,&end)!=1||!end)return false;
    row+=end;
    for(;;){
        end=0;
        if(b->arity==32||sscanf(row,"%63s of type borrowed FileResource%n",name,&end)!=1||!end||!identifier69(name))return false;
        for(int j=0;j<b->arity;j++)if(!strcmp(name,params[j]))return false;
        strcpy(params[b->arity++],name);row+=end;
        if(strncmp(row," and ",5))break;
        row+=5;
    }
    snprintf(tail,sizeof tail," giving back %s implements",b->record);
    if(strcmp(row,tail))return false;
    char aliases[32][64];unsigned char origin[32];int count=0;
    while(cur&&!strncmp(cur,"        create ",15)){
        row=next81(&cur);end=0;
        if(count==32||sscanf(row,"        create %63s of type borrowed FileResource set to %63s%n",name,field,&end)!=2||
           !end||row[end]||!identifier69(name))return false;
        int from=-1;
        for(int k=0;k<b->arity;k++){
            if(!strcmp(params[k],name))return false;
            if(!strcmp(params[k],field))from=k;
        }
        for(int k=0;k<count;k++){
            if(!strcmp(aliases[k],name))return false;
            if(!strcmp(aliases[k],field))from=origin[k];
        }
        if(from<0)return false;
        strcpy(aliases[count],name);origin[count++]=from;
    }
    bool assigned[32]={0};
    snprintf(tail,sizeof tail,"        give back build %s providing",b->record);
    if(!(row=next81(&cur))||strcmp(row,tail))return false;
    for(int i=0;i<b->width;i++){
        end=0;row=next81(&cur);
        if(!row||strspn(row," ")!=12||sscanf(row," %63s as %63s%n",field,name,&end)!=2||!end||row[end])return false;
        int dest=0;while(dest<b->width&&strcmp(field,b->field[dest]))dest++;
        if(dest==b->width||assigned[dest])return false;
        assigned[dest]=true;
        int j=0;while(j<b->arity&&strcmp(name,params[j]))j++;
        if(j==b->arity)for(int k=0;k<count;k++)if(!strcmp(name,aliases[k])){j=origin[k];break;}
        if(j>=b->arity)return false;
        b->origin[dest]=(unsigned char)j;
    }
#undef LINE94
    return (!cur||!*cur)&&valid94(b);
}
#include "selector98.h"
static int borrow94(int argc,char **argv){
    bool exporting=!strcmp(argv[1],"borrow-export");
    if((exporting&&argc!=4)||(!exporting&&(argc<5||argc>6)))return cli_error("expected borrow-export PROVIDER CONTRACT or borrow-use CONTRACT CLIENT check|run|build [OUTPUT]");
    size_t n=0;Borrow94 b={.magic="BORROW1"};
    char *raw=e3b_read_file(argv[2],exporting?S1_SOURCE_MAX:sizeof b,&n,false,false);
    int rc=2;
    if(!raw)goto bad;
    if(exporting){
        if(!instantiate100(raw,&n))goto bad;
        char exported101[64]={0};
        char *next101=strchr(raw,'\n');
        if(next101&&!strncmp(next101+1,"    export ",11)){
            char *after=strchr(next101+1,'\n');
            if(!after||after-next101<=12||after-next101>75||memchr(raw,0,n))goto bad;
            memcpy(exported101,next101+12,(size_t)(after-next101-12));
            if(!identifier69(exported101))goto bad;
            memmove(next101,after,strlen(after)+1);n=strlen(raw);
        }
        if(memchr(raw,0,n)||!(strstr(raw," giving back borrowed FileResource implements")?selector98(raw,&b):provider94(raw,&b)))goto bad;
        if(*exported101&&strcmp(exported101,b.routine))goto bad;
        e3b_digest((char*)&b,sizeof b-sizeof b.digest,b.digest);
        if(!e3n_write(argv[3],(char*)&b,sizeof b))goto bad;
        free(raw);return 0;
    }
    if(n!=sizeof b)goto bad;
    memcpy(&b,raw,n);
    char digest[65];e3b_digest(raw,sizeof b-sizeof b.digest,digest);
    bool selector=valid_selector98(&b);
    if(memcmp(digest,b.digest,65)||(!selector&&!valid94(&b)))goto bad;
    bool build=!strcmp(argv[4],"build");
    if((build&&argc!=6)||(!build&&(argc!=5||(strcmp(argv[4],"check")&&strcmp(argv[4],"run")))))goto bad;
    free(raw);raw=e3b_read_file(argv[3],S1_SOURCE_MAX,&n,false,false);
    if(!raw||memchr(raw,0,n))goto bad;
    char *body=raw,*line=next81(&body),mod[64];int end=0;
    if(!body||sscanf(line,"module %63s contains%n",mod,&end)!=1||!end||line[end]||!identifier69(mod))goto bad;
    char dir[]="/tmp/idiom-borrow-XXXXXX",path[128];
    if(!mkdtemp(dir))goto bad;
    snprintf(path,sizeof path,"%s/main.idiom",dir);
    FILE *f=fopen(path,"wx");
    if(!f){rmdir(dir);goto bad;}
    if(selector){
        const char *args[]={"origin0","origin1"};
        fprintf(f,SELECT98 "\n",mod,b.routine,args[0],args[1],rel98[b.origin[2]],b.field[0],args[b.origin[0]],args[b.origin[1]]);
    }else{
    fprintf(f,"%s\n    blueprint %s defines\n",line,b.record);
    for(int i=0;i<b.width;i++)fprintf(f,"        property %s of type borrowed FileResource\n",b.field[i]);
    fprintf(f,"    routine %s of type calculation taking ",b.routine);
    for(int i=0;i<b.arity;i++)fprintf(f,"%sorigin%d of type borrowed FileResource",i?" and ":"",i);
    fprintf(f," giving back %s implements\n        give back build %s providing\n",b.record,b.record);
    for(int i=0;i<b.width;i++)fprintf(f,"            %s as origin%d\n",b.field[i],b.origin[i]);
    }
    fputs(body,f);
    int failed=ferror(f);if(fclose(f))failed=1;
    if(!failed){
        char *args[]={argv[0],argv[4],path,"-o",build?argv[5]:NULL,NULL};
        e6a_report_mode=6;rc=cli_compile(argv[4],build?5:3,args);
    }
    unlink(path);rmdir(dir);free(raw);return rc;
bad:
    free(raw);return cli_error("invalid borrowed file record contract, client or output");
}
