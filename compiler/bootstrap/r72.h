#include <dirent.h>
/* Output uses exact filename bytes in hex so tabs and newlines are unambiguous. */
static int r72_files(const char *path){
    DIR *dir=opendir(path);
    if(!dir){perror(path);return 1;}
    int rc=0;
    for(;;){
        errno=0;
        struct dirent *e=readdir(dir);
        if(!e){if(errno){perror(path);rc=1;}break;}
        if(!strcmp(e->d_name,".")||!strcmp(e->d_name,".."))continue;
        struct stat st;
        if(fstatat(dirfd(dir),e->d_name,&st,AT_SYMLINK_NOFOLLOW)){
            perror("fstatat");rc=1;continue;
        }
        printf("%s\t%lld\t%lld\t",S_ISREG(st.st_mode)?"file":S_ISDIR(st.st_mode)?"directory":S_ISLNK(st.st_mode)?"link":"other",(long long)st.st_size,(long long)st.st_mtime);
        for(unsigned char *p=(unsigned char *)e->d_name;*p;p++)printf("%02x",*p);
        putchar('\n');
    }
    if(closedir(dir)||fflush(stdout)||ferror(stdout))rc=1;
    return rc;
}
static int r72_tools(int argc,char **argv){
    char exe[PATH_MAX],script[PATH_MAX];
    ssize_t n=readlink("/proc/self/exe",exe,sizeof(exe)-1);
    if(n<1||n>=sizeof(exe)-1)return 2;
    exe[n]=0;
    char *slash=strrchr(exe,'/');
    if(!slash)return 2;
    *slash=0;
    if(snprintf(script,sizeof script,"%s/../share/idiom/r72.py",exe)>=(int)sizeof script)return 2;
    *slash='/';
    char **args=calloc(argc+5,sizeof *args);
    if(!args)return 2;
    args[0]="python3";args[1]="-I";args[2]=script;args[3]=exe;
    for(int i=1;i<argc;i++)args[i+3]=argv[i];
    execvp(args[0],args);perror("python3");free(args);return 2;
}
static int r73_native_tool(const char *file){
    char path[PATH_MAX];
    ssize_t n=readlink("/proc/self/exe",path,sizeof(path)-1);
    if(n<=0||n>=(ssize_t)sizeof(path)-1)return 2;
    path[n]=0;
    char *tail=strrchr(path,'/');
    if(!tail)return 2;
    const char *suffix="/../share/idiom/table-json";
    if((size_t)(tail-path)+strlen(suffix)>=sizeof(path))return 2;
    strcpy(tail,suffix);
    execl(path,path,file,(char *)NULL);
    perror("table-json");return 2;
}
