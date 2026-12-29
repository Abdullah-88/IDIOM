static int origin82[65536],countRows82;
#include "selectors82.h"
/* Original line positions for the two lowered continuations. */
static int split80_header,split80_site,split80_span;
static int split80_line(int line){
    if(line>0&&line<=countRows82)return origin82[line];
    if(!split80_site||line<=split80_header)return line;
    if(line==split80_header+1)return split80_header+2;
    if(line==split80_header+2)return split80_header;
    if(line==split80_header+3)return split80_header+4;
    if(line==split80_site-1)return split80_header+1;
    if(line<split80_site)return line+1;
    if(line<split80_site+split80_span)return line;
    if(line==split80_site+split80_span)return split80_header+3;
    return line-split80_span-1;
}
static int source80_row(const char *src,const char *at){
    int n=1;while(src<at)if(*src++=='\n')n++;
    return n;
}
/* Split a direct borrowed-result choice into two static projections. Keeping
 * the entire continuation in both arms makes existing IDIOM ownership joins
 * and release checks cover both possible owners. Only argument-count guards
 * are hoisted, since they are immutable and independent of callee bindings. */
static char *conditional80(const char *src){
    if(strstr(src,"r80alternative")||strchr(src,'\r'))return NULL;
    const char *marker=" giving back borrowed FileResource implements\n        if number of arguments ";
    const char *mid=strstr(src,marker);
    if(!mid)return NULL;
    if(strstr(mid+1,marker))return selectors82(src);
    const char *start=mid;
    while(start>src&&start[-1]!='\n')start--;
    if(strncmp(start,"    routine ",12))return NULL;
    const char *name=start+12,*sig=strchr(name,' ');
    if(!sig||sig>=mid||sig-name>63||sig==name)return NULL;
    char id[64]={0};memcpy(id,name,(size_t)(sig-name));
    if(!identifier69(id))return NULL;
    const char *guard=strchr(mid,'\n')+9,*end=strchr(guard,'\n');
    if(!end||end-guard>120||end-guard<5||memcmp(end-5," then",5))return NULL;
    const char *ops[]={"greater than ","less than ","is ","at least ","at most "};
    const char *expr=mid+strlen(marker);
    bool matched=false;
    for(size_t i=0;i<5;i++){
        size_t n=strlen(ops[i]);
        if(strncmp(expr,ops[i],n))continue;
        const char *num=expr+n;
        size_t digits=strspn(num,"0123456789");
        if(digits&&digits<=9&&num+digits==end-5)matched=true;
    }
    if(!matched)return NULL;
    const char *a=end+1,*b=strchr(a,'\n');
    if(!b||strncmp(a,"            give back ",22)||strncmp(b,"\n        otherwise\n            give back ",41))return NULL;
    const char *second=b+19,*after=strchr(second,'\n');
    if(!after||strncmp(after,"\n    routine ",13))return NULL;
    const char *mainfn=strstr(after,"\n    routine main of type action implements\n");
    if(!mainfn)return NULL;
    char needle[160];snprintf(needle,sizeof needle," of type borrowed FileResource set to %s taking ",id);
    const char *call=strstr(mainfn,needle);
    if(!call)return NULL;
    const char *site=call;
    while(site>mainfn&&site[-1]!='\n')site--;
    if(strncmp(site,"            create ",19))return NULL;
    const char *handler=strstr(call,"\n        recover taking ");
    if(!handler)return NULL;
    const char *callee=call+strlen(needle)-8-strlen(id);
    /* All calls share the same immutable selector. Split once and
       substitute every direct declaration in the selected continuation. */
    size_t prefix=(size_t)(callee-call);
    for(const char *it=src;(it=strstr(it,id));it+=strlen(id)){
        if(it==name)continue;
        if(it>=callee&&it<handler&&!strncmp(it-prefix,needle,strlen(needle))){
            const char *row=it-prefix;
            while(row>site&&row[-1]!='\n')row--;
            if(!strncmp(row,"            create ",19)&&!memchr(row,'"',(size_t)(it-row)))continue;
        }
        if(it>src&&(isalnum((unsigned char)it[-1])||it[-1]=='_'))continue;
        char next=it[strlen(id)];
        if(!isalnum((unsigned char)next)&&next!='_')return NULL;
    }
    char *out=NULL;size_t size=0;
    FILE *f=open_memstream(&out,&size);if(!f)return NULL;
    fwrite(src,1,(size_t)(guard-src-8),f);
    fwrite(a+4,1,(size_t)(b-a-4),f);
    fputs("\n    routine r80alternative",f);
    fwrite(sig,1,(size_t)(guard-8-sig),f);
    fwrite(second+4,1,(size_t)(site-second-4),f);
    fprintf(f,"            %.*s\n",(int)(end-guard),guard);
    for(int branch=0;branch<2;branch++){
        if(branch)fputs("            otherwise\n",f);
        for(const char *line=site;line<=handler;){
            const char *stop=strchr(line,'\n');
            if(!stop||stop>handler||strncmp(line,"            ",12)){fclose(f);free(out);return NULL;}
            fputs("    ",f);
            const char *match=strstr(line,needle);
            if(branch&&match&&match<stop&&!strncmp(line,"            create ",19)){
                callee=match+prefix;
                fwrite(line,1,(size_t)(callee-line),f);
                fputs("r80alternative",f);
                line=callee+strlen(id);
            }
            fwrite(line,1,(size_t)(stop-line+1),f);
            line=stop+1;
        }
    }
    fputs(handler+1,f);
    if(fclose(f)||size>S1_SOURCE_MAX){free(out);return NULL;}
    split80_header=source80_row(src,start);
    split80_site=source80_row(src,site);
    split80_span=source80_row(site,handler);
    return out;
}
