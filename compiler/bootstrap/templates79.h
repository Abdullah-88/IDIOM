#include "binary82.h"
/* Source-bearing templates for trusted local stores. Each direct edge pins
 * its complete child. Materialize only in a private per-link directory. */
typedef struct {char name[64],digest[65];const char *args;int state;} Template79;
typedef struct {const char *store;char *work,*driver;int count;Template79 entries[60];} Build79;
static char *read79(const char *dir,const char *name,char hash[65]){
    char file[PATH_MAX];size_t n;
    if(!r60_name(name)||!e3_path(file,dir,name,".idt"))return NULL;
    char *raw=e3b_read_file(file,S1_SOURCE_MAX+16384,&n,false,false);
    if(!raw)return NULL;
    e3b_digest(raw,n,hash);
    if(n<66||raw[64]!='\n'){free(raw);return NULL;}
    char checksum[65];e3b_digest(raw+65,n-65,checksum);
    if(memcmp(raw,checksum,64)){free(raw);return NULL;}
    if(!strncmp(raw+65,"IDIOM-BINARY-2 ",15)){
        char *decoded=decode82(raw,n,name);free(raw);return decoded;
    }
    if(memchr(raw,0,n)){free(raw);return NULL;}
    return raw;
}
static int archive79(int argc,char **v){
    if(argc<5||argc>64||!r60_name(v[4]))return cli_error("resource-template SOURCE STORE NAME [DEPENDENCIES...]");
    char dest[PATH_MAX],hash[65],*body=NULL,*raw=NULL;
    size_t n=0,len=0;bool nul=false,ok=false;
    char *src=e3b_read_file(v[2],S1_SOURCE_MAX,&n,false,false);
    if(!instantiate100(src,&n))goto done;
    if(!src||!platform_utf8((unsigned char*)src,n,&nul)||nul||memchr(src,'\r',n)||
       e3_has_import(src)||!strstr(src," generic over ")||!e3_path(dest,v[3],v[4],".idt"))goto done;
    FILE *f=open_memstream(&body,&len);if(!f)goto done;
    bool binary=!strcmp(v[1],"resource-binary-template");
    fprintf(f,"%s %s\n",binary?"IDIOM-BINARY-2":"IDIOM-TEMPLATE-1",v[4]);
    for(int i=5;i<argc;i++){
        for(int j=4;j<i;j++)if(!strcmp(v[i],v[j])){fclose(f);goto done;}
        char *child=read79(v[3],v[i],hash);
        if(!child){fclose(f);goto done;}
        free(child);fprintf(f,"%s %s\n",v[i],hash);
    }
    fputc(10,f);
    if(binary){
        if(!encode82(f,v[4],src)){fclose(f);goto done;}
    }else fputs(src,f);
    if(fclose(f))goto done;
    e3b_digest(body,len,hash);
    raw=malloc(len+65);
    if(raw){
        memcpy(raw,hash,64);raw[64]='\n';memcpy(raw+65,body,len);
        ok=e3n_write(dest,raw,len+65);
    }
done:
    free(src);free(raw);free(body);
    return ok?0:cli_error("invalid template, unavailable dependency or existing destination");
}
static bool visit79(Build79 *b,const char *name,const char *pin){
    int i=0;
    while(i<b->count&&strcmp(name,b->entries[i].name))i++;
    if(i==b->count)return false;
    Template79 *t=b->entries+i;
    if(t->state)return t->state==2&&(!pin||!strcmp(pin,t->digest));
    t->state=1;
    char *raw=read79(b->store,name,t->digest);
    if(!raw)return false;
    bool ok=false;
    char *body=raw+65,*source=strstr(body,"\n\n"),path[PATH_MAX],types[2048],header[96];
    if(!source||(pin&&strcmp(pin,t->digest)))goto done;
    *source=0;source+=2;
    snprintf(header,sizeof header,"IDIOM-TEMPLATE-1 %s",name);
    char *pos=NULL,*line=strtok_r(body,"\n",&pos);
    if(!line||strcmp(line,header)||!e3_path(path,b->work,name,".idiom"))goto done;
    if(snprintf(types,sizeof types,"--type=%s",t->args)>=(int)sizeof types)goto done;
    char *args[67]={b->driver,"resource-pack",path,b->work,t->name,types};
    int count=6;
    while((line=strtok_r(NULL,"\n",&pos))){
        char *space=strchr(line,' ');
        if(!space||count>=65)goto done;
        *space++=0;
        if(!visit79(b,line,space))goto done;
        args[count++]=line;
    }
    if(!e3n_write(path,source,strlen(source))||r60_link(count,args))goto done;
    t->state=2;ok=true;
done:
    free(raw);return ok;
}
static int instantiate79(int argc,char **v){
    if(argc<7||argc>66)return cli_error("resource-instantiate CLIENT STORE OUTPUT ROOT NAME:T=FAMILY [...]");
    char work[]="/tmp/idiom-template-XXXXXX";
    Build79 b={.store=v[3],.work=work,.driver=v[0]};
    if(!mkdtemp(work))return cli_error("temporary directory unavailable");
    int rc=3;
    for(int i=6;i<argc;i++){
        char *sep=strchr(v[i],':');
        if(!sep||sep-v[i]>=64||!sep[1])goto done;
        Template79 *t=b.entries+b.count++;
        memcpy(t->name,v[i],(size_t)(sep-v[i]));t->args=sep+1;
        if(!r60_name(t->name))goto done;
    }
    if(!visit79(&b,v[5],NULL))goto done;
    for(int i=0;i<b.count;i++)if(b.entries[i].state!=2)goto done;
    char *args[]={v[0],"resource-link",v[2],work,v[4],v[5],NULL};
    rc=r60_link(6,args);
done:
    e3n_remove_work(work);
    return rc?cli_error("check template pins, reachable units and explicit family bindings"):0;
}
/* Use the linker's full edge and object verification before displaying a unit. */
static int inspect79(int argc,char **v){
    if(argc!=4)return cli_error("resource-inspect STORE NAME");
    char work[]="/tmp/idiom-inspect-XXXXXX";
    if(!mkdtemp(work))return cli_error("temporary directory unavailable");
    R60Graph g={.store=v[2],.work=work};
    size_t n=0;
    char *self=e3b_read_file("/proc/self/exe",128u<<20,&n,true,false);
    if(self){e3b_digest(self,n,g.compiler);free(self);}
    bool valid=*g.compiler&&r60_visit(&g,v[3],NULL);
    e3n_remove_work(work);
    if(!valid)return cli_error("unavailable or incompatible resource interface, object or dependency");
    printf("{\"root\":\"%s\",\"units\":[",v[3]);
    for(int i=0;i<g.count;i++){
        R60Unit *u=g.units+i;
        printf("%s{\"name\":\"%s\",\"digest\":\"%s\",\"result\":\"%s\",\"parameters\":[",i?",":"",u->name,u->hash,r62_family(*u->signature));
        for(int j=1;u->signature[j];j++){
            char c=u->signature[j],family=r65_base(c);
            printf("%s{\"type\":\"%s\",\"mode\":\"%s\"}",j>1?",":"",r62_family(family),family!=c?"borrowed":c=='I'?"value":"consuming");
        }
        printf("]}");
    }
    puts("]}");
    return 0;
}

/* Immutable, source-free specializations in a trusted local cache. */
static int compare80(const void *a,const void *b){
    return strcmp(((const Template79 *)a)->name,((const Template79 *)b)->name);
}
static bool verify80(const char *dir,const char *root,const char *compiler,int count,const char *key,bool publishing){
    struct stat st;
    if(lstat(dir,&st)||!S_ISDIR(st.st_mode))return false;
    char tmp[]="/tmp/idiom-cache-XXXXXX";
    if(!mkdtemp(tmp))return false;
    R60Graph g={.store=dir,.work=tmp};strcpy(g.compiler,compiler);
    bool ok=r60_visit(&g,root,NULL)&&g.count==count;
    if(ok){
        char receipt[129],path[PATH_MAX];
        snprintf(receipt,sizeof receipt,"%s%s",key,g.units[0].hash);
        ok=e3_path(path,dir,"specialization",".pin");
        if(ok&&publishing)ok=e3n_write(path,receipt,128);
        else if(ok){
            size_t len=0;
            char *saved=e3b_read_file(path,128,&len,false,false);
            ok=saved&&len==128&&!memcmp(saved,receipt,128);
            free(saved);
        }
    }
    e3n_remove_work(tmp);return ok;
}
/* Resolve the actual host compiler, including a changed PATH binding. */
static bool host88(const char *cc,char *digest){
    char path[PATH_MAX],real[PATH_MAX];
    const char *env=getenv("PATH");
    if(!env)env="/bin:/usr/bin";
    for(;;){
        size_t n=strcspn(env,":");
        int used=strchr(cc,'/')||!n?snprintf(path,sizeof path,"%s",cc):
            snprintf(path,sizeof path,"%.*s/%s",(int)n,env,cc);
        if(used>0&&used<PATH_MAX&&!access(path,X_OK)&&realpath(path,real)){
            size_t size=0;
            char *bytes=e3b_read_file(real,256u<<20,&size,true,false);
            if(!bytes)return false;
            e3b_digest(bytes,size,digest);free(bytes);return true;
        }
        if(strchr(cc,'/')||!env[n])return false;
        env+=n+1;
    }
}
static int specialize80(int argc,char **v){
    if(argc<6||argc>65||!r60_name(v[4]))return cli_error("resource-specialize STORE CACHE ROOT NAME:T=FAMILY [...]");
    char work[PATH_MAX],target[PATH_MAX],key[65],compiler[65];
    Build79 b={.store=v[2],.driver=v[0],.work=work};
    size_t n=0;
    char *exe=e3b_read_file("/proc/self/exe",128u<<20,&n,true,false);
    if(!exe)return cli_error("compiler unavailable");
    e3b_digest(exe,n,compiler);free(exe);
    const char *cc=getenv("IDIOM_CC");if(!cc||!*cc)cc="gcc";
    for(int i=5;i<argc;i++){
        const char *sep=strchr(v[i],':');
        if(!sep||sep-v[i]>=64||!sep[1]||strlen(sep+1)>2039)return cli_error("invalid specialization binding");
        Template79 *t=b.entries+b.count++;
        memcpy(t->name,v[i],(size_t)(sep-v[i]));t->args=sep+1;
        if(!r60_name(t->name)||strspn(t->args,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_,=")!=strlen(t->args))
            return cli_error("invalid specialization name or type");
    }
    qsort(b.entries,b.count,sizeof(Template79),compare80);
    for(int i=0;i<b.count;i++){
        Template79 *t=b.entries+i;
        if(i&&!strcmp(t->name,t[-1].name))return cli_error("repeated provider");
        char *raw=read79(b.store,t->name,t->digest);
        if(!raw)return cli_error("missing or damaged template");
        free(raw);
    }
    char *data=NULL;
    FILE *f=open_memstream(&data,&n);
    if(!f)return cli_error("cache descriptor unavailable");
    char driver88[65];
    if(!host88(cc,driver88)){fclose(f);free(data);return cli_error("host compiler unavailable");}
    fprintf(f,"IDIOM-CACHE-2 %s %s %s %zu:%s\n",compiler,driver88,v[4],strlen(cc),cc);
    for(int i=0;i<b.count;i++)fprintf(f,"%s:%s %s\n",b.entries[i].name,b.entries[i].args,b.entries[i].digest);
    if(fclose(f)){free(data);return cli_error("cache descriptor unavailable");}
    e3b_digest(data,n,key);free(data);
    if(!e3_path(target,v[3],key,"")||!e3_path(work,v[3],".build-XXXXXX",""))return cli_error("cache path too long");
    struct stat st;
    if(!lstat(target,&st)){
        if(!verify80(target,v[4],compiler,b.count,key,false))return cli_error("cached interface or object failed validation");
        puts(target);return 0;
    }
    if(errno!=ENOENT||!mkdtemp(work))return cli_error("cache unavailable");
    int rc=3;
    char pins[60][65];
    for(int i=0;i<b.count;i++)strcpy(pins[i],b.entries[i].digest);
    if(!visit79(&b,v[4],NULL))goto done;
    for(int i=0;i<b.count;i++){
        char path[PATH_MAX];
        Template79 *t=b.entries+i;
        if(t->state!=2||strcmp(pins[i],t->digest)||!e3_path(path,work,t->name,".idiom")||unlink(path))goto done;
    }
    if(!verify80(work,v[4],compiler,b.count,key,true))goto done;
    if(!rename(work,target)){puts(target);return 0;}
    if((errno==EEXIST||errno==ENOTEMPTY)&&verify80(target,v[4],compiler,b.count,key,false))rc=0;
done:
    e3n_remove_work(work);
    if(rc)return cli_error("specialization failed, check bindings and pinned dependencies");
    puts(target);return 0;
}

/* IDSP v1. A path-independent binding contract, with big-endian lengths.
 * The consumer verifies each provider before consulting its local cache. */
static int contract81(int argc,char **v){
    if(argc<6||argc>65||!r60_name(v[4]))return cli_error("resource-contract STORE OUTPUT ROOT PROVIDER:T=TYPE ...");
    char *buf=NULL;size_t size=0;
    FILE *out=open_memstream(&buf,&size);if(!out)return 3;
    bool valid=true,root=false;char names[60][64]={0};
    fwrite("IDSP\1",1,5,out);fputc(argc-5,out);fputc((int)strlen(v[4]),out);fputs(v[4],out);
    for(int i=5;i<argc;i++){
        const char *spec=v[i],*sep=strchr(spec,':');
        size_t n=strlen(spec);
        if(!sep||sep==spec||sep-spec>=64||!sep[1]||n>2103||
           strspn(sep+1,"abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_,=")!=strlen(sep+1)){valid=false;break;}
        char *name=names[i-5];memcpy(name,spec,(size_t)(sep-spec));
        for(int j=5;j<i;j++)if(!strcmp(name,names[j-5]))valid=false;
        if(!strcmp(name,v[4]))root=true;
        char digest[65];char *archive=read79(v[2],name,digest);
        if(!archive){valid=false;break;}free(archive);
        fputc((int)(n>>8),out);fputc((int)(n&255),out);fwrite(spec,1,n,out);fwrite(digest,1,64,out);
    }
    if(fclose(out))valid=false;
    char sum[65];
    if(valid&&root){
        e3b_digest(buf,size,sum);
        char *data=realloc(buf,size+64);
        if(data){buf=data;memcpy(buf+size,sum,64);valid=e3n_write(v[3],buf,size+64);}
        else valid=false;
    }else valid=false;
    free(buf);return valid?0:cli_error("cannot write specialization contract");
}
static int consume81(int argc,char **v){
    if(argc!=5)return cli_error("resource-consume STORE CACHE CONTRACT");
    size_t n=0;char *raw=e3b_read_file(v[4],140000,&n,false,false);
    int rc=3;char *args[66]={v[0],"resource-specialize",v[2],v[3]};
    char digest[65],root[64]={0};
    if(!raw||n<72||memcmp(raw,"IDSP\1",5))goto done;
    n-=64;e3b_digest(raw,n,digest);if(memcmp(raw+n,digest,64))goto done;
    int count=(unsigned char)raw[5];size_t width=(unsigned char)raw[6],pos=7;
    if(!count||count>60||!width||width>=64||pos+width>n||memchr(raw+pos,0,width))goto done;
    memcpy(root,raw+pos,width);args[4]=root;pos+=width;
    for(int i=0;i<count;i++){
        if(pos+2>n)goto done;
        size_t len=256u*(unsigned char)raw[pos]+(unsigned char)raw[pos+1];pos+=2;
        if(!len||len>2103||pos+len+64>n||memchr(raw+pos,0,len))goto done;
        char *spec=args[5+i]=strndup(raw+pos,len);pos+=len;
        if(!spec)goto done;
        char *sep=strchr(spec,':');if(!sep||sep-spec>=64)goto done;
        *sep=0;
        char *archive=read79(v[2],spec,digest);*sep=':';
        if(!archive)goto done;
        free(archive);
        if(memcmp(digest,raw+pos,64))goto done;
        pos+=64;
    }
    if(pos==n)rc=specialize80(count+5,args);
done:
    free(raw);for(int i=5;i<65;i++)free(args[i]);
    return rc?cli_error("invalid contract, provider mismatch or specialization failure"):0;
}
#include "versions90.h"
