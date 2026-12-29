/* Local reference storage is lowered to typed lexical views, one per
 * element. The IDIOM binding resolver tracks their actual owner through
 * returned views. Keep one physical row per statement for diagnostics. */
static char *views86(const char *src,bool report){
    if(!strstr(src," of type list of borrowed FileResource"))return lower86(src,report);
    if(strstr(src,"r86stored")||strchr(src,'\r'))return NULL;
    char *copy=strdup(src),*cursor=copy,*line,*raw=NULL;
    size_t length=0;
    FILE *out=open_memstream(&raw,&length);
    char bucket[64]={0},var[64],name[64],index[8];
    bool ok=false,inMain=false,closed=false;
    int count=0,reads=0;
    if(!copy||!out)goto done;
    while((line=next81(&cursor))){
        if(!strcmp(line,"    routine main of type action implements"))inMain=true;
        int indent=(int)strspn(line," "),end=0;
        char *s=line+indent;
        if(*bucket&&*s&&indent<12)closed=true;
        if(strstr(s," of type list of borrowed FileResource")){
            if(!inMain||*bucket||indent!=12||sscanf(s,"create mutable %63s of type list of borrowed FileResource set to empty list of borrowed FileResource%n",bucket,&end)!=1||
                !end||s[end]||!identifier69(bucket))goto done;
            /* No binding with the same name may be hidden by expansion. */
            for(const char *p=src;(p=strstr(p,bucket));p+=strlen(bucket)){
                const char *tail=p+strlen(bucket);
                if((p==src||p[-1]==' ')&&!strncmp(tail," of type ",9)&&tail!=src+(line-copy)+indent+15+strlen(bucket))goto done;
            }
            fputc('\n',out);
        }else if(*bucket&&!strncmp(s,"append ",7)){
            char *into=strstr(s+7," into ");
            if(closed||indent!=12||count==64||!into||strcmp(into+6,bucket))goto done;
            *into=0;
            char *expr=s+7,*take=strstr(expr," taking ");
            if(take){
                *take=0;
                if(!identifier69(expr))goto done;
                *take=' ';
                char *arg=take+8;
                for(;;){
                    char *more=strstr(arg," and ");
                    if(more)*more=0;
                    if(!identifier69(arg))goto done;
                    if(!more)break;
                    *more=' ';arg=more+5;
                }
            }else if(!identifier69(expr))goto done;
            fprintf(out,"            create r86stored%d of type borrowed FileResource set to %s\n",count++,expr);
        }else if(*bucket&&strstr(s," of type borrowed FileResource set to item at index ")){
            if(closed||indent!=12||sscanf(s,"create %63s of type borrowed FileResource set to item at index %7[0-9] in %63s%n",var,index,name,&end)!=3||
               !end||s[end]||!identifier69(var)||strcmp(name,bucket)||atoi(index)>=count)goto done;
            fprintf(out,"            create %s of type borrowed FileResource set to r86stored%d\n",var,atoi(index));
            reads++;
        }else if(*line||cursor)fprintf(out,"%s\n",line);
    }
    ok=reads>0;
done:
    if(out&&fclose(out))ok=false;
    free(copy);
    char *result=ok&&length<=S1_SOURCE_MAX?lower86(raw,report):NULL;
    free(raw);return result;
}
/* Local borrowed records are lowered field by field, preserving line numbers.
 * The regular loan plan validates each alias, including returned references. */
static char *records88(const char *src,bool report){
    if(!strstr(src,"    blueprint ")||!strstr(src," of type borrowed FileResource")||
       !strstr(src," set to build "))return views86(src,report);
    if(strstr(src,"r88field")||strchr(src,'\r'))return NULL;
    char *copy=strdup(src),*cur=copy,*row,*raw=NULL;
    char typ[64]={0},fields[32][64],obj[64]={0},a[64],b[64],c[64];
    char objects91[32][64];int records91=0;
    int width=0,next=0,used=0;bool definition=false,closed=false,ok=false,inmain=false;
    size_t length=0;FILE *out=open_memstream(&raw,&length);
    if(!copy||!out)goto done;
    while((row=next81(&cur))){
        int n=0;
        if(!strcmp(row,"    routine main of type action implements"))inmain=true;
        if(*obj&&*row&&strspn(row," ")<12)closed=true;
        if(!strncmp(row,"    blueprint ",14)){
            if(*typ||inmain||sscanf(row," blueprint %63s defines%n",typ,&n)!=1||!n||row[n]||!identifier69(typ))goto done;
            definition=true;fputc('\n',out);continue;
        }
        if(definition&&!strncmp(row,"        property ",17)){
            if(width==32||sscanf(row," property %63s of type borrowed FileResource%n",a,&n)!=1||!n||row[n]||!identifier69(a))goto done;
            for(int j=0;j<width;j++)if(!strcmp(fields[j],a))goto done;
            strcpy(fields[width++],a);fputc('\n',out);continue;
        }
        definition=false;
        if(*obj&&next<width){
            if(strspn(row," ")!=16||sscanf(row," %63s as %63s%n",a,b,&n)!=2||!n||row[n]||
               strcmp(a,fields[next])||!identifier69(b))goto done;
            fprintf(out,"            create r88field%d of type borrowed FileResource set to %s\n",(records91-1)*width+next++,b);
        }else if(strstr(row," set to build ")){
            if(!inmain||closed||records91==32||!width||strspn(row," ")!=12||
               sscanf(row," create %63s of type %63s set to build %63s providing%n",obj,a,b,&n)!=3||
               !n||row[n]||!identifier69(obj)||strcmp(typ,a)||strcmp(typ,b))goto done;
            strcpy(objects91[records91++],obj);next=0;
            for(const char *p=src;(p=strstr(p,obj));p+=strlen(obj))
                if((p==src||p[-1]==' ')&&!strncmp(p+strlen(obj)," of type ",9)&&p-src!=row-copy+19)goto done;
            fputc('\n',out);
        }else if(*obj&&sscanf(row," create %63s of type borrowed FileResource set to %63s from %63s%n",a,b,c,&n)==3&&n){
            if(closed||row[n]||strspn(row," ")!=12||!identifier69(a))goto done;
            int record=0;while(record<records91&&strcmp(c,objects91[record]))record++;
            if(record==records91)goto done;
            int j=0;while(j<width&&strcmp(b,fields[j]))j++;
            if(j==width)goto done;
            fprintf(out,"            create %s of type borrowed FileResource set to r88field%d\n",a,record*width+j);used++;
        }else fprintf(out,"%s\n",row);
    }
    ok=used&&next==width;
done:
    if(out&&fclose(out))ok=false;
    free(copy);
    char *result=ok&&length<=S1_SOURCE_MAX?views86(raw,report):NULL;
    free(raw);return result;
}

/* Keep the source row as the type witness during affine plan construction.
 * Only the main routine has a mixed-family slot table in this profile. */
/* Inline a pure multi-origin record constructor. Only formal parameters
 * can escape. Lower all fields to loans at the call, even if unused. */
static char *returned89(const char *src,bool report){
    if(!strstr(src,"    blueprint ")||!strstr(src," giving back ")||
       !strstr(src,"        give back build "))return records88(src,report);
    char *copy=strdup(src),*cur=copy,*row,*raw=NULL;
    size_t length=0;
    FILE *out=open_memstream(&raw,&length);
    char fn[64]={0},type[64],params[32][64],fields[32][64],actual[32][64],obj[64],a[64],b[64],name[64];
    int origin[32]={0},stage=0,arity=0,width92=0;bool used[32]={0};
    bool mainSeen=false,ok=false;
    if(!copy||!out)goto done;
    while((row=next81(&cur))){
        int end=0;
        if(!stage&&!strncmp(row,"        property ",17))width92++;
        if(stage==0&&!strncmp(row,"    routine ",12)){
            if(width92<1||width92>32)goto done;
            if(strspn(row," ")!=4||sscanf(row," routine %63s of type calculation taking %n",fn,&end)!=1||!end||!identifier69(fn))goto done;
            char *tail=row+end;
            for(;;){
                end=0;
                if(arity==32||sscanf(tail,"%63s of type borrowed FileResource%n",params[arity],&end)!=1||
                   !end||!identifier69(params[arity]))goto done;
                for(int k=0;k<arity;k++)if(!strcmp(params[k],params[arity]))goto done;
                arity++;tail+=end;
                if(strncmp(tail," and ",5))break;
                tail+=5;
            }
            end=0;
            if(sscanf(tail," giving back %63s implements%n",type,&end)!=1||!end||tail[end]||!identifier69(type))goto done;
            stage=1;
        }else if(stage==1){
            if(sscanf(row," give back build %63s providing%n",a,&end)!=1||!end||row[end]||
               strspn(row," ")!=8||strcmp(a,type))goto done;
            stage=2;
        }else if(stage>=2&&stage<width92+2){
            int i=stage-2;
            if(sscanf(row," %63s as %63s%n",fields[i],a,&end)!=2||!end||row[end]||
               strspn(row," ")!=12||!identifier69(fields[i]))goto done;
            int j=0;while(j<arity&&strcmp(a,params[j]))j++;
            if(j==arity)goto done;
            used[j]=true;origin[i]=j;
            stage++;
        }else if(stage==width92+2&&!mainSeen&&*row){
            if(strcmp(row,"    routine main of type action implements"))goto done;
            for(int k=0;k<arity;k++)if(!used[k])goto done;
            mainSeen=true;
            fprintf(out,"%s\n",row);
            continue;
        }else if(stage>=width92+2&&mainSeen&&strspn(row," ")==12&&
                 sscanf(row," create %63s of type %63s set to %63s taking %n",obj,b,name,&end)==3&&end&&!strcmp(name,fn)){
            if(strcmp(b,type)||!identifier69(obj))goto done;
            char *tail=row+end;
            for(int j=0;j<arity;j++){
                if(j){if(strncmp(tail," and ",5))goto done;tail+=5;}
                if(sscanf(tail,"%63s%n",actual[j],&end)!=1||!identifier69(actual[j])||!strcmp(actual[j],obj))goto done;
                tail+=end;
            }
            if(*tail)goto done;
            fprintf(out,"            create %s of type %s set to build %s providing\n",obj,type,type);
            for(int j=0;j<width92;j++)fprintf(out,"                %s as %s\n",fields[j],actual[origin[j]]);
            stage=width92+3;
            continue;
        }else{
            fprintf(out,"%s\n",row);
            continue;
        }
        fputc('\n',out);
    }
    ok=stage==width92+3;
done:
    if(out&&fclose(out))ok=false;
    free(copy);
    char *result=ok&&length<=S1_SOURCE_MAX?records88(raw,report):NULL;
    free(raw);return result;
}

#include "tree92.h"
static char *r59compile(const char *src,bool report){
    if(!report&&strstr(src," of type FileResource\n")&&strstr(src,"        property ")&&strstr(src," of type list of ")&&strstr(src," as move "))return tree92(src);
    if(!strstr(src," of type BufferResource ")&&!strstr(src," backed by BufferResource"))return returned89(src,report);
    char *copy=strdup(src),*cur=copy,*line,*raw=NULL;
    size_t size=0;FILE *out=open_memstream(&raw,&size);
    int row=0,seen=0;bool valid=false,mainSeen=false;
    char names91[32][64]={"BufferResource"};int families91=1;
    buffers88=(Buffers88){0};
    if(!copy||!out)goto done;
    while((line=next81(&cur))){
        row++;
        if(!strncmp(line,"    routine ",12)){
            if(mainSeen||strcmp(line,"    routine main of type action implements"))goto done;
            mainSeen=true;
        }
        if(!strncmp(line,"    resource ",13)){
            int end=0;char name[64];
            if(mainSeen||families91==32||sscanf(line,"    resource %63s backed by BufferResource%n",name,&end)!=1||
               !end||line[end]||!identifier69(name)||!isupper((unsigned char)name[0])||
               !strcmp(name,"FileResource")||!strcmp(name,"TcpResource")||!strcmp(name,"ByteBuffer"))goto done;
            for(int j=0;j<families91;j++)if(!strcmp(name,names91[j]))goto done;
            int familyId=families91++;
            strcpy(names91[familyId],name);fputc(10,out);
            char helpers98[16][64];int steps98[16][16],lengths98[16]={0},calls98[16]={0},total98=0;
            while(cur&&!strncmp(cur,"        routine ",16)){
                if(total98==16)goto done;
                char *helper97=helpers98[total98];
                int *actions97=steps98[total98],used97=0;
                char param[64],family[64],expected[192];int consumed=0;
                line=next81(&cur);row++;fputc(10,out);
                if(sscanf(line,"        routine %63s of type action taking %63s of type %63s implements%n",helper97,param,family,&consumed)!=3||
                    !consumed||line[consumed]||strcmp(family,name)||!identifier69(helper97)||!identifier69(param)||
                    !strcmp(helper97,"main")||!strcmp(helper97,param))goto done;
                while(cur&&!strncmp(cur,"            ",12)){
                    if(used97==16)goto done;
                    line=next81(&cur);row++;fputc(10,out);
                    const char *forms[]={"show length of","clear","show","reverse"};
                    int action=0;
                    for(int k=0;k<4;k++){
                        snprintf(expected,sizeof expected,"            %s %s",forms[k],param);
                        if(!strcmp(expected,line))action=k+1;
                    }
                    if(!action){
                        int z=0;
                        for(;z<total98;z++){
                            snprintf(expected,sizeof expected,"            perform %s taking %s",helpers98[z],param);
                            if(!strcmp(expected,line))break;
                        }
                        if(z==total98||used97+lengths98[z]>16){
                            snprintf(r76_diag,sizeof r76_diag,"IDIOM-S1|E6B-DISPOSE002|%d|21",row);
                            goto done;
                        }
                        memcpy(actions97+used97,steps98[z],lengths98[z]*sizeof(int));
                        used97+=lengths98[z];calls98[z]++;continue;
                    }
                    actions97[used97++]=action;
                }
                if(!used97)goto done;
                for(int z=0;z<total98;z++)if(!strcmp(helper97,helpers98[z])){
                    snprintf(r76_diag,sizeof r76_diag,"IDIOM-S1|E6B-DISPOSE001|%d|17",row-used97);goto done;
                }
                lengths98[total98++]=used97;
            }
            if(cur&&!strncmp(cur,"        dispose ",16)){
                char local[64],familyName[64],expected[180];int consumed=0;
                line=next81(&cur);row++;fputc(10,out);
                if(sscanf(line,"        dispose taking %63s of type %63s then%n",local,familyName,&consumed)!=2||
                   !consumed||line[consumed]||strcmp(familyName,name)||!identifier69(local))goto done;
                int depth=0;
                bool alt[17]={0},filled[17]={0};
                while(cur&&!strncmp(cur,"            ",12)){
                    line=next81(&cur);row++;fputc(10,out);
                    int spaces=strspn(line," ");
                    if(spaces%4||spaces>12+4*depth)goto done;
                    int level=(spaces-12)/4;
                    bool otherwise=!strcmp(line+spaces,"otherwise");
                    while(depth>level+(int)otherwise){
                        if(!filled[depth]||buffers88.disposals[familyId]>=16)goto done;
                        buffers88.ops[familyId][buffers88.disposals[familyId]++]=6;
                        depth--;
                    }
                    int op=buffers88.disposals[familyId];
                    if(op>=16)goto done;
                    if(otherwise){
                        if(depth!=level+1||!filled[depth]||alt[depth])goto done;
                        buffers88.ops[familyId][op]=5;buffers88.disposals[familyId]++;
                        alt[depth]=true;filled[depth]=false;continue;
                    }
                    line+=4*depth;
                    filled[depth]=true;
                    if(!strncmp(line,"            if ",15)){
                        char limit[7],target[64];int end94=0;
                        char cmp[24];
                        if(sscanf(line," if length of %63s %23[a-z ]%6[0-9] then%n",target,cmp,limit,&end94)!=3||
                           !end94||line[end94]||strcmp(target,local))goto done;
                        int mode=!strcmp(cmp,"greater than ")?0:!strcmp(cmp,"less than ")?1:
                            !strcmp(cmp,"is ")?2:!strcmp(cmp,"at least ")?3:-1;
                        if(mode<0)goto done;
                        buffers88.ops[familyId][op]=10+mode*1000000+atoi(limit);buffers88.disposals[familyId]++;
                        depth++;filled[depth]=alt[depth]=false;continue;
                    }
                    if(!strncmp(line,"            perform ",20)){
                        int z=0;
                        for(;z<total98;z++){
                            snprintf(expected,sizeof expected,"            perform %s taking %s",helpers98[z],local);
                            if(!strcmp(expected,line))break;
                        }
                        if(z==total98||op+lengths98[z]>16){
                            if(total98>1)snprintf(r76_diag,sizeof r76_diag,"IDIOM-S1|E6B-DISPOSE002|%d|%d",row,21+4*depth);
                            goto done;
                        }
                        memcpy(buffers88.ops[familyId]+op,steps98[z],lengths98[z]*sizeof(int));
                        buffers88.disposals[familyId]+=lengths98[z];calls98[z]++;continue;
                    }
                    snprintf(expected,sizeof expected,"            show length of %s",local);
                    int instruction=!strcmp(line,expected)?1:0;
                    snprintf(expected,sizeof expected,"            clear %s",local);
                    if(!strcmp(line,expected))instruction=2;
                    snprintf(expected,sizeof expected,"            show %s",local);
                    if(!strcmp(line,expected))instruction=3;
                    snprintf(expected,sizeof expected,"            reverse %s",local);
                    if(!strcmp(line,expected))instruction=4;
                    if(!instruction)goto done;
                    buffers88.ops[familyId][op]=instruction;
                    buffers88.disposals[familyId]++;
                }
                while(depth){
                    if(!filled[depth--]||buffers88.disposals[familyId]>=16)goto done;
                    buffers88.ops[familyId][buffers88.disposals[familyId]++]=6;
                }
                if(!buffers88.disposals[familyId])goto done;
            }
            for(int z=0;z<total98;z++)if(!calls98[z])goto done;
            continue;
        }
        char *type=strstr(line," of type ");
        int family=0;
        char prefix[160];
        if(type)for(int j=0;j<families91;j++){
            snprintf(prefix,sizeof prefix," of type %s ",names91[j]);
            if(!strncmp(type,prefix,strlen(prefix))){family=8801+j;break;}
        }
        if(family){
            strcat(prefix,"set to buffer containing ");
            if(!mainSeen||buffers88.n==64||strncmp(type,prefix,strlen(prefix)))goto done;
            char *text=type+strlen(prefix);
            buffers88.families[buffers88.n]=family;
            size_t length=strlen(text);
            if(length<2||text[0]!='"'||text[length-1]!='"'||strcspn(text+1,"\"\\{}")!=length-2)goto done;
            buffers88.rows[buffers88.n++]=row;*type=0;
            fprintf(out,"%s of type FileResource set to read resource open at %s\n",line,text);
        }else{
            if(!strcmp(line,"            attempt"))seen++;
            fprintf(out,"%s\n",line);
        }
    }
    valid=mainSeen&&seen>=1&&buffers88.n>0;
done:
    if(out&&fclose(out))valid=false;
    free(copy);
    char *result=valid&&size<=S1_SOURCE_MAX?lower86(raw,report):NULL;
    if(buffers88.used!=buffers88.n){free(result);result=NULL;}
    buffers88=(Buffers88){0};free(raw);return result;
}
