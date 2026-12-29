/* Calls actual generated functions from the production compiler or a verbatim slice. */
#define main idiom_generated_main
#include GRAPH_GENERATED_C
#undef main
#include <assert.h>
static void closure(int r[3][3],int n) { for(int k=0;k<n;k++)for(int i=0;i<n;i++)for(int j=0;j<n;j++)r[i][j]|=r[i][k]&&r[k][j]; }
static void decode(unsigned code,int n,int state[3][3],int all[3][3],int direct[3][3]){
 for(int i=0;i<n;i++)for(int j=0;j<n;j++){state[i][j]=(int)(code%3);code/=3;all[i][j]=state[i][j]!=0;direct[i][j]=state[i][j]==1;}
 closure(all,n);closure(direct,n);
}
static void graph_trial(unsigned code){
 int s[3][3]={0},a[3][3]={0},d[3][3]={0};decode(code,3,s,a,d);
 idiom_gc_root_node *mark=idiom_gc_root_mark();
 idiom_list_rec_SGEdge edges=idiom_list_rec_SGEdge_empty();idiom_gc_root(&edges,idiom_gc_trace_list_rec_SGEdge);
 for(int i=0;i<3;i++)for(int j=0;j<3;j++)if(s[i][j])idiom_list_rec_SGEdge_append(&edges,(idiom_record_SGEdge){i,j,s[i][j]-1});
 idiom_record_SGPlan p=idiom_r_sg_plan(3,edges);idiom_gc_root(&p,idiom_gc_trace_record_SGPlan);
 bool finite=!(d[0][0]||d[1][1]||d[2][2]);assert(p.f_okInput&&p.f_finiteShape==finite);
 assert(p.f_components.len==3&&p.f_directGroupsAt.len==3&&p.f_fullOrder.len==3);
 for(int i=0;i<3;i++)for(int j=0;j<3;j++){
 assert((p.f_components.data[i]==p.f_components.data[j])==(i==j||(a[i][j]&&a[j][i])));
 assert((p.f_directGroupsAt.data[i]==p.f_directGroupsAt.data[j])==(i==j||(d[i][j]&&d[j][i])));}
 if(finite){int pos[3]={-1,-1,-1};assert(p.f_directOrderIds.len==3);for(int i=0;i<3;i++){int64_t v=p.f_directOrderIds.data[i];assert(v>=0&&v<3&&pos[v]==-1);pos[v]=i;}for(int i=0;i<3;i++)for(int j=0;j<3;j++)if(s[i][j]==1)assert(pos[i]>pos[j]);}else assert(p.f_directOrderIds.len==0);
 idiom_gc_root_restore(mark);idiom_gc_collect();
}
static void inventory_trial(unsigned code,int n){
 int s[3][3]={0},a[3][3]={0},d[3][3]={0};decode(code,n,s,a,d);bool finite=true,supported=true;
 char json[8192];size_t z=0;
 #define ADD(...) do { int written=snprintf(json+z,sizeof json-z,__VA_ARGS__);assert(written>=0&&(size_t)written<sizeof json-z);z+=(size_t)written; } while(0)
 ADD("{\"blueprints\":[");
 for(int i=0;i<n;i++){
 if(i){ADD(",");}ADD("{\"name\":\"%c\",\"type_param\":null,\"properties\":[{\"name\":\"value\",\"typ\":{\"name\":\"integer\",\"element\":null}}",'A'+i);
 for(int j=0;j<n;j++)if(s[i][j]){
 ADD(",{\"name\":\"p%d\",\"typ\":",j);
 if(s[i][j]==2)ADD("{\"name\":\"list\",\"element\":");
 ADD("{\"name\":\"%c\",\"element\":null}",'A'+j);if(s[i][j]==2)ADD("}");ADD("}");}
 ADD("]}");if(d[i][i])finite=false;for(int j=0;j<n;j++)if(i!=j&&a[i][j]&&a[j][i])supported=false;
 }ADD("]}");supported&=finite;
 #undef ADD
 idiom_gc_root_node *mark=idiom_gc_root_mark();idiom_record_NodeTree t=idiom_r_scan_tree(json);idiom_gc_root(&t,idiom_gc_trace_record_NodeTree);assert(!strcmp(t.f_error,""));
 int64_t bs=idiom_r_member(t.f_items,0,"blueprints");assert(bs>=0);
 idiom_record_SGInventory p=idiom_r_sg_inventory(t.f_items,bs);idiom_gc_root(&p,idiom_gc_trace_record_SGInventory);
 assert(p.f_okInput&&p.f_finiteShape==finite&&p.f_supportedLayout==supported);
 if(supported){int pos[3]={-1,-1,-1};assert(p.f_orderedIds.len==(size_t)n);for(int i=0;i<n;i++){int64_t bp=p.f_orderedIds.data[i];const char *nm=idiom_r_field_text(t.f_items,bp,"name");assert(strlen(nm)==1&&nm[0]>='A'&&nm[0]<'A'+n);int v=nm[0]-'A';assert(pos[v]==-1);pos[v]=i;}for(int i=0;i<n;i++)for(int j=0;j<n;j++)if(i!=j&&s[i][j])assert(pos[i]>pos[j]);}else assert(p.f_orderedIds.len==0);
 idiom_gc_root_restore(mark);idiom_gc_collect();
}
static void check_inventory(const char *json,bool valid,bool finite,bool supported,size_t count){
 idiom_gc_root_node *mark=idiom_gc_root_mark();idiom_record_NodeTree t=idiom_r_scan_tree(json);idiom_gc_root(&t,idiom_gc_trace_record_NodeTree);assert(!strcmp(t.f_error,""));
 int64_t bs=idiom_r_member(t.f_items,0,"blueprints");idiom_record_SGInventory p=idiom_r_sg_inventory(t.f_items,bs);idiom_gc_root(&p,idiom_gc_trace_record_SGInventory);
 assert(p.f_okInput==valid&&p.f_finiteShape==finite&&p.f_supportedLayout==supported&&p.f_orderedIds.len==count);
 idiom_gc_root_restore(mark);idiom_gc_collect();
}
static void boundary(void){
 check_inventory("{\"blueprints\":[]}",true,true,true,0);
 check_inventory("{}",false,false,false,0);
 check_inventory("{\"blueprints\":[{\"name\":\"A\",\"type_param\":null,\"properties\":[{\"name\":\"p\",\"typ\":{\"name\":\"Missing\",\"element\":null}}]}]}",false,false,false,0);
 check_inventory("{\"blueprints\":[{\"name\":\"A\",\"type_param\":null,\"properties\":[]},{\"name\":\"A\",\"type_param\":null,\"properties\":[]}]}",false,false,false,0);
 check_inventory("{\"blueprints\":[{\"name\":\"A\",\"type_param\":\"T\",\"properties\":[]}]}",false,false,false,0);
 check_inventory("{\"blueprints\":[{\"name\":\"A\",\"type_param\":null,\"properties\":[{\"name\":\"p\",\"typ\":{\"name\":\"list\",\"element\":{\"name\":\"list\",\"element\":{\"name\":\"A\",\"element\":null}}}}]}]}",true,true,false,0);
 check_inventory("{\"blueprints\":[{\"name\":\"M1__A\",\"type_param\":null,\"properties\":[{\"name\":\"p\",\"typ\":{\"name\":\"M2__A\",\"element\":null}}]},{\"name\":\"M2__A\",\"type_param\":null,\"properties\":[]}]}",true,true,true,2);
}
int main(void){for(unsigned i=0;i<19683;i++)graph_trial(i);puts("PASS 19683 graph classifications");fflush(stdout);for(unsigned i=0;i<81;i++)inventory_trial(i,2);for(unsigned i=0;i<256;i++)inventory_trial((i*7919u)%19683u,3);puts("PASS 337 canonical inventory classifications and layout order");boundary();puts("PASS 7 inventory boundary controls");idiom_cleanup();return 0;}
