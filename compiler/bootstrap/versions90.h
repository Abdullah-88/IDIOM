/* Trusted local version store. Only root choices require backtracking.
 * Every child must match its parent's full template digest. */
#include <dirent.h>
typedef struct {int a,b,c;} Version90;
static int compare90(const void *p,const void *q){
    const Version90 *x=p,*y=q;
    if(x->a!=y->a)return y->a-x->a;
    return x->b!=y->b?y->b-x->b:y->c-x->c;
}
static bool parse90(const char *s,Version90 *v,const char *suffix){
    char canonical[64];
    if(sscanf(s,"%9d.%9d.%9d",&v->a,&v->b,&v->c)!=3||v->a<0||v->b<0||v->c<0)return false;
    snprintf(canonical,sizeof canonical,"%d.%d.%d%s",v->a,v->b,v->c,suffix);
    return !strcmp(s,canonical);
}
typedef struct {char name[64],hash[65];Version90 version;bool done;} Pin90;
typedef struct {const char *store,*tmp;Pin90 pins[60];int count;Version90 lo,hi;} Resolve90;
static bool select90(Resolve90 *r,const char *name,const char *pin){
    if(!r60_name(name)||strlen(name)>=64)return false;
    for(int i=0;i<r->count;i++)if(!strcmp(name,r->pins[i].name))
        return r->pins[i].done&&pin&&!strcmp(pin,r->pins[i].hash);
    if(r->count>=60)return false;
    char dir[PATH_MAX],target[PATH_MAX];
    if(!e3_path(dir,r->store,name,"")||!e3_path(target,r->tmp,name,".idt"))return false;
    DIR *d=opendir(dir);if(!d)return false;
    Version90 list[256],v;int n=0;
    struct dirent *entry;
    while((entry=readdir(d)))if(parse90(entry->d_name,&v,".idt")){
        if(n==256){closedir(d);return false;}
        list[n++]=v;
    }
    closedir(d);qsort(list,n,sizeof v,compare90);
    int mark=r->count;
    for(int i=0;i<n;i++){
        v=list[i];
        if(!pin&&(compare90(&v,&r->lo)>0||compare90(&v,&r->hi)<=0))continue;
        char file[PATH_MAX],leaf[48],hash[65];size_t len;
        snprintf(leaf,sizeof leaf,"%d.%d.%d",v.a,v.b,v.c);
        if(!e3_path(file,dir,leaf,".idt"))return false;
        char *data=e3b_read_file(file,S1_SOURCE_MAX+16384,&len,false,false);
        if(!data)continue;
        e3b_digest(data,len,hash);
        if(len<82||memcmp(data+65,"IDIOM-BINARY-2 ",15)||(pin&&strcmp(pin,hash))){free(data);continue;}
        bool written=e3n_write(target,data,len);free(data);
        if(!written)return false;
        char *decoded=read79(r->tmp,name,hash);
        Pin90 *p=r->pins+r->count++;
        strcpy(p->name,name);strcpy(p->hash,hash);p->version=v;p->done=false;
        char *end=decoded?strstr(decoded+65,"\n\n"):NULL;
        bool ok=end!=NULL;
        if(end){
            *end=0;char *cursor=NULL,*line=strtok_r(decoded+65,"\n",&cursor);
            while((line=strtok_r(NULL,"\n",&cursor))){
                char *space=strchr(line,' ');
                if(!space){ok=false;break;}
                *space++=0;
                if(!select90(r,line,space)){ok=false;break;}
            }
        }
        free(decoded);
        if(ok){p->done=true;return true;}
        while(r->count>mark){
            char path[PATH_MAX];
            if(!e3_path(path,r->tmp,r->pins[--r->count].name,".idt")||unlink(path))return false;
        }
    }
    return false;
}
static int resolve90(int argc,char **argv){
    if(argc<8||argc>67)return cli_error("resource-resolve STORE CACHE ROOT MIN MAX BINDINGS...");
    char tmp[]="/tmp/idiom-resolve-XXXXXX";
    Resolve90 r={.store=argv[2],.tmp=tmp};
    if(!parse90(argv[5],&r.lo,"")||!parse90(argv[6],&r.hi,"")||compare90(&r.lo,&r.hi)<=0||!mkdtemp(tmp))
        return cli_error("invalid version interval or temporary directory");
    int rc;
    if(select90(&r,argv[4],NULL)){
        char *args[66]={argv[0],"resource-specialize",tmp,argv[3],argv[4]};
        for(int i=7;i<argc;i++)args[i-2]=argv[i];
        rc=specialize80(argc-2,args);
        if(!rc)for(int i=0;i<r.count;i++){
            Pin90 *p=r.pins+i;Version90 v=p->version;
            fprintf(stderr,"%s %d.%d.%d %s\n",p->name,v.a,v.b,v.c,p->hash);
        }
    }else rc=cli_error("no compatible pinned binary version");
    e3n_remove_work(tmp);return rc;
}
