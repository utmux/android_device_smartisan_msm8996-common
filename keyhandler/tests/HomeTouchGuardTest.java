package org.mokee.settings.device.smartisan;

public final class HomeTouchGuardTest {
    private static void check(boolean b, String label) {
        if (!b) throw new AssertionError(label);
        System.out.println("PASS " + label);
    }
    private static boolean tap(HomeTouchGuard g, int device, long down, boolean expect) {
        boolean d = g.backDown(device, down, down, 0);
        boolean u = g.backUp(device, down);
        return d == expect && u == expect;
    }
    public static void main(String[] args) {
        HomeTouchGuard g = new HomeTouchGuard();
        check(tap(g,8,100,false),"standalone FPC passes immediately");
        g.homePressed(556329); g.homeReleased(556474);
        check(tap(g,8,556534,true),"observed first press +60ms");
        g.homePressed(558513); g.homeReleased(558626);
        g.homePressed(558701); g.homeReleased(558880);
        check(tap(g,8,558933,true),"observed double-click companion BACK +53ms");
        check(tap(g,8,562379,false),"observed independent later tap");
        g.homePressed(600000);
        check(tap(g,8,600030,true),"BACK while physically held");
        g.homeReleased(602500);
        check(tap(g,8,602560,true),"long press release companion");
        check(tap(g,8,602621,false),"outside 120ms passes without delay");
        check(tap(g,8,599990,false),"earlier event not retroactively suppressed");
        g.homePressed(605000); g.homeReleased(605100);
        check(g.backDown(8,605160,605160,0),"suppressed down");
        check(g.backDown(8,605160,605160,0),"same callback remains suppressed");
        check(g.backDown(8,605160,605161,1),"matching repeat remains suppressed");
        check(!g.backUp(9,605160),"other input device up unaffected");
        check(!g.backUp(8,605159),"unpaired up unaffected");
        check(g.backUp(8,605160),"paired up suppressed");
        check(!g.backUp(8,605160),"pair cleared after up");
        g.homePressed(700000);
        check(tap(g,8,710001,false),"missing home release cannot suppress forever");
        g.homeReleased(710010);
        check(tap(g,8,710070,true),"actual delayed release still correlated");
        g.homePressed(720000); g.homePressed(720000); g.homeReleased(720010);
        check(g.backDown(8,720020,720020,0),"stale blocked pair created");
        check(tap(g,8,720200,false),"next genuine touch clears lost release");
    }
}
