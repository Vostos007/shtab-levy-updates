package fr.vostos.shtablevy;

public class UsageWindowTest {
    public static void main(String[] args) {
        UsageWindow w=new UsageWindow();
        w.open("game",0);w.open("social",400);w.close("game",450);w.stop(600);
        w.open("game",800);
        var result=w.finish(1000);
        if(result.get("game")!=600L||result.get("social")!=200L)throw new AssertionError(result);
        int[][] cases={{47,60,0,0},{48,60,0,80},{59,60,80,0},{60,60,80,100},
            {85,60,0,100},{86,60,100,0},{0,0,0,0},{1,0,0,100},{100,-1,0,0}};
        for(int[] c:cases)if(UsageWindow.threshold(c[0],c[1],c[2])!=c[3])throw new AssertionError();
        System.out.println("PASS foreground time, lock gaps, overlap, thresholds and deduplication");
    }
}
