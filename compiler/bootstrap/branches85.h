/* Structured owner paths. Each split has two terminating child streams.
 * Bindings are encoded implicitly by their position in a path. */
static bool readToken82(const unsigned char **p,const unsigned char *end,char *name);
typedef struct {char names[64][64];int used;} Path85;
static bool encodePath85(FILE *out,const char **src,const char *type,const char *routine,Path85 *path,int depth){
    if(depth>12)return false;
    const char *s=*src;
    for(;;){
        int indent=8+4*depth;
        if(*s!='\n'||strspn(s+1," ")!=(size_t)indent)return false;
        s+=1+indent;
        char arg[64],var[64],typ[64],target[64],digits[9];int n=0;
        if(sscanf(s,"give back %63s%n",arg,&n)==1&&n){
            if(strcmp(arg,path->names[path->used-1])||s[n]!='\n')return false;
            *src=s+n;fputc(1,out);return true;
        }
        int code=0;
        if(sscanf(s,"if number of arguments greater than %8[0-9] then%n",digits,&n)==1&&n)code=7;
        else if(sscanf(s,"if number of arguments less than %8[0-9] then%n",digits,&n)==1&&n)code=8;
        else if(sscanf(s,"if number of arguments is %8[0-9] then%n",digits,&n)==1&&n)code=9;
        if(code){
            unsigned limit=(unsigned)atoi(digits);
            fputc(code,out);
            for(int j=0;j<4;j++)fputc((limit>>(8*j))&255,out);
            int start=path->used;
            *src=s+n;
            if(!encodePath85(out,src,type,routine,path,depth+1))return false;
            path->used=start;
            s=*src;
            if(*s!='\n'||strspn(s+1," ")!=(size_t)indent||strncmp(s+1+indent,"otherwise\n",10))return false;
            *src=s+1+indent+9;
            return encodePath85(out,src,type,routine,path,depth+1);
        }
        n=0;
        if(path->used>=64||sscanf(s,"create %63s of type %63s set to %63s taking %63s%n",var,typ,target,arg,&n)!=4||
           !n||strcmp(arg,path->names[path->used-1])||strcmp(typ,type)||!id82(var)||!strcmp(target,routine)||
           lookup83(path->names,path->used,var)>=0)return false;
        strcpy(path->names[path->used++],var);
        fputc(2,out);if(!token82(out,target))return false;
        s+=n;
    }
}
static bool decodePath85(FILE *f,const unsigned char **cursor,const unsigned char *end,const char *type,int owner,int *next,int depth){
    if(depth>12)return false;
    int indent=8+4*depth;
    while(*cursor<end){
        int code=*(*cursor)++;
        if(code==1){
            fprintf(f,"%*sgive back value%d\n",indent,"",owner);return true;
        }
        if(code==2){
            char name[64];
            if(*next>=64||!readToken82(cursor,end,name))return false;
            fprintf(f,"%*screate value%d of type %s set to %s taking value%d\n",indent,"",*next,type,name,owner);
            owner=(*next)++;continue;
        }
        if(code<7||code>9||end-*cursor<4)return false;
        unsigned limit=0;
        for(int j=0;j<4;j++)limit|=(unsigned)*(*cursor)++<<(8*j);
        if(limit>99999999)return false;
        fprintf(f,"%*sif number of arguments %s %u then\n",indent,"",code==7?"greater than":code==8?"less than":"is",limit);
        if(!decodePath85(f,cursor,end,type,owner,next,depth+1))return false;
        fprintf(f,"%*sotherwise\n",indent,"");
        return decodePath85(f,cursor,end,type,owner,next,depth+1);
    }
    return false;
}
