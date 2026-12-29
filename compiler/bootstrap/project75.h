/* Linux project operations. Stage all changes before installing any of them. */
typedef struct {char *name;char staged[PATH_MAX],backup[PATH_MAX];struct stat orig;bool ready,installed;} R75File;
typedef struct {R75File *files;size_t n,cap;bool tests;} R75Project;
static bool r75scan(R75Project *p,const char *dir,int depth){
    if(depth>64)return false;
    struct dirent **names=NULL;
    int count=scandir(dir,&names,NULL,alphasort);
    if(count<0)return false;
    bool ok=true;
    for(int i=0;ok&&i<count;i++){
        const char *name=names[i]->d_name;
        if(!strcmp(name,".")||!strcmp(name,".."))continue;
        char path[PATH_MAX];struct stat st;
        int n=snprintf(path,sizeof path,"%s/%s",dir,name);
        if(n<0||n>=(int)sizeof path||lstat(path,&st)||S_ISLNK(st.st_mode)){ok=false;break;}
        if(S_ISDIR(st.st_mode)){ok=r75scan(p,path,depth+1);continue;}
        const char *suffix=p->tests?".test.idiom":".idiom";
        if((size_t)n<strlen(suffix)||strcmp(path+n-strlen(suffix),suffix))continue;
        if(!S_ISREG(st.st_mode)||(!p->tests&&st.st_nlink!=1)){ok=false;break;}
        if(p->n==p->cap){
            size_t nc=p->cap?2*p->cap:16;
            if(nc>4096){ok=false;break;}
            R75File *more=realloc(p->files,nc*sizeof *more);
            if(!more){ok=false;break;}
            p->cap=nc;p->files=more;
        }
        R75File *f=p->files+p->n++;
        *f=(R75File){.orig=st,.name=strdup(path)};
        if(!f->name)ok=false;
    }
    for(int i=0;i<count;i++)free(names[i]);
    free(names);return ok;
}
static bool r75unchanged(R75File *f){
    struct stat st;
    return !lstat(f->name,&st)&&st.st_dev==f->orig.st_dev&&st.st_ino==f->orig.st_ino&&
        st.st_mode==f->orig.st_mode&&st.st_size==f->orig.st_size&&
        st.st_mtim.tv_sec==f->orig.st_mtim.tv_sec&&st.st_mtim.tv_nsec==f->orig.st_mtim.tv_nsec;
}
/* Full-file unified hunks preserve trailing-newline changes without
 * spawning a host utility. File names are scanned by r75scan. */
static size_t rows85(const char *s,size_t n){
    size_t count=n&&s[n-1]!='\n';
    for(size_t i=0;i<n;i++)if(s[i]=='\n')count++;
    return count;
}
static bool lines85(const char *s,size_t n,int prefix){
    for(size_t i=0;i<n;){
        const char *end=memchr(s+i,'\n',n-i);
        size_t width=end?(size_t)(end-(s+i))+1:n-i;
        if(putchar(prefix)==EOF||fwrite(s+i,1,width,stdout)!=width)return false;
        if(!end&&fputs("\n\\ No newline at end of file\n",stdout)==EOF)return false;
        i+=width;
    }
    return true;
}
static bool patch85(const char *file,const char *old,size_t a,const char *next,size_t b){
    size_t left=rows85(old,a),right=rows85(next,b);
    return printf("--- %s\n+++ formatted\n@@ -%d,%zu +%d,%zu @@\n",file,left!=0,left,right!=0,right)>0&&
        lines85(old,a,'-')&&lines85(next,b,'+')&&!fflush(stdout);
}
static int r75project(bool tests,bool preview){
    struct stat st;
    R75Project p={.tests=tests};int rc=2;
    if(lstat("idiom.toml",&st)||!S_ISREG(st.st_mode))return cli_error("Run from a project root");
    const char *dirs[]={"src","tests","test"};
    for(int j=0;j<3;j++){
        if(lstat(dirs[j],&st)){if(errno==ENOENT)continue;goto finish;}
        if(!S_ISDIR(st.st_mode)||!r75scan(&p,dirs[j],0))goto finish;
    }
    if(!p.n)goto finish;
    if(tests){
        char **args=calloc(p.n+3,sizeof *args);if(!args)goto finish;
        args[0]="/proc/self/exe";args[1]="test";
        for(size_t j=0;j<p.n;j++)args[j+2]=p.files[j].name;
        rc=cli_process(args);free(args);goto finish;
    }
    for(size_t j=0;j<p.n;j++){
        R75File *f=&p.files[j];char tmp[PATH_MAX];
        if(strlen(f->name)+32>=sizeof tmp)goto finish;
        snprintf(tmp,sizeof tmp,"%s.fmt-XXXXXX",f->name);
        if(!mkdtemp(tmp))goto finish;
        if(!e3_path(f->staged,tmp,"new","")||!e3_path(f->backup,tmp,"old",""))goto finish;
        char *args[]={"/proc/self/exe","fmt",f->name,"-o",f->staged,NULL};
        if(cli_process(args)||!r75unchanged(f))goto finish;
        size_t a,b;
        char *old=e3b_read_file(f->name,S1_SOURCE_MAX,&a,false,false);
        char *next=e3b_read_file(f->staged,S1_SOURCE_MAX+1,&b,false,false);
        if(!old||!next){free(old);free(next);goto finish;}
        f->ready=a!=b||memcmp(old,next,a);
        bool printed=!preview||!f->ready||patch85(f->name,old,a,next,b);
        free(old);free(next);
        if(!printed)goto finish;
        if(preview){
            continue;
        }
        if(f->ready&&(chmod(f->staged,f->orig.st_mode&0777)||link(f->name,f->backup)))goto finish;
    }
    if(preview){rc=0;goto finish;}
    for(size_t j=0;j<p.n;j++){
        R75File *f=&p.files[j];if(!f->ready)continue;
        if(!r75unchanged(f)||rename(f->staged,f->name))goto finish;
        f->installed=true;
    }
    rc=0;
finish:
    for(size_t j=p.n;j>0;j--){
        R75File *f=&p.files[j-1];
        if(f->installed&&rc&&rename(f->backup,f->name)){
            fprintf(stderr,"Restore original from %s\n",f->backup);free(f->name);continue;
        }
        if(f->installed&&!rc)puts(f->name);
        if(*f->staged){
            unlink(f->staged);unlink(f->backup);
            char *end=strrchr(f->staged,'/');if(end){*end=0;rmdir(f->staged);}
        }
        free(f->name);
    }
    free(p.files);
    if(rc==2)fprintf(stderr,"Project operation failed. Check sources and paths.\n");
    return rc;
}
