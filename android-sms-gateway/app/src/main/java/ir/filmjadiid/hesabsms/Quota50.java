package ir.filmjadiid.hesabsms;
final class Quota50 {
    static int next(boolean observed,double gb,int warned){
        if(!observed || !Double.isFinite(gb) || gb<0) return -1;
        if(gb>=50) return 0;
        return warned==1 ? -1 : 1;
    }
}
