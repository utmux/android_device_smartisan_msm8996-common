/* SPDX-License-Identifier: Apache-2.0 */
package org.mokee.settings.device.smartisan;

/** Correlates only genuine FPC BACK events with the mechanical HOME press. */
final class HomeTouchGuard {
    private static final long RELEASE_GRACE_MS = 120;
    private static final long MAX_HELD_MS = 10000;
    private long homeDown = -1;
    private long homeUp = -1;
    private int blockedDevice = -1;
    private long blockedDown = -1;

    synchronized void homePressed(long when) {
        // Duplicate queue/dispatch callbacks for the very same event are harmless.
        if (when == homeDown) return;
        homeDown = when;
        homeUp = -1;
    }

    synchronized void homeReleased(long when) {
        if (homeDown >= 0 && homeUp < 0 && when >= homeDown) homeUp = when;
    }

    synchronized boolean backDown(int device, long downTime, long when, int repeat) {
        if (blockedDevice == device && blockedDown == downTime) return true;
        if (repeat != 0) return false;
        // A new genuine down supersedes a stale pair from a lost release.
        if (blockedDevice == device) clearPair();
        if (homeDown < 0 || when < homeDown) return false;
        if (homeUp < 0) {
            if (when - homeDown > MAX_HELD_MS) return false;
        } else if (when - homeUp > RELEASE_GRACE_MS) {
            return false;
        }
        blockedDevice = device;
        blockedDown = downTime;
        return true;
    }

    synchronized boolean backUp(int device, long downTime) {
        if (blockedDevice != device || blockedDown != downTime) return false;
        clearPair();
        return true;
    }

    private void clearPair() {
        blockedDevice = -1;
        blockedDown = -1;
    }
}
