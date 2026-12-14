package fr.vostos.shtablevy;

import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

final class UsageWindow {
    private final Map<String,Long> totals=new HashMap<>();
    private String active;
    private long since;

    void open(String id,long time){
        stop(time);
        active=id;
        since=time;
    }
    void close(String id,long time){
        if(Objects.equals(id,active))stop(time);
    }
    void stop(long time){
        if(active!=null)totals.merge(active,Math.max(0,time-since),Long::sum);
        active=null;
    }
    Map<String,Long> finish(long now){
        stop(now);
        return totals;
    }
    static int threshold(long minutes,int limit,int previous){
        if(minutes<=0||limit<0)return 0;
        int level=minutes>=limit?100:minutes*5>=limit*4L?80:0;
        return level>previous?level:0;
    }
}
