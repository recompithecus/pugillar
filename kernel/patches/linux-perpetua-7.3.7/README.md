# Two USB-PD patches for linux-perpetua 7.3.7

I wrote these for my own SM-X910. This repository's build doesn't use them.
With `pr/pps-source-limit` they made direct charging start with a cable and
charger port that offer PPS at 3 A at most, and also with one that offers 5 A.

| Patch | What it does |
|---|---|
| `0019-tcpm-no-power-request-during-vdm-discovery.patch` | TCPM finishes its Discover Identity before a power request goes out, and stops asking a charger that answers Not_Supported |
| `0020-sm5714-find-the-source-after-a-hard-reset.patch` | The SM5714 driver finds the charger again after a hard reset |

The files are exactly the ones in the kernel I ran on 2026-12-30. At 3 A it
charged for almost 19 minutes, until I unplugged it. I don't know of a hard
reset in that time, so 0020 is not shown to help.

- My kernel has other patches before these. On this repository's
  `sm5714_usbpd.c`, 0020 only applies with fuzz (`patch -p1`, one hunk).
- I haven't run them on this repository's 7.2.9.
- Mainline has the second half of 0019 as
  [4df6e486fb59](https://git.kernel.org/torvalds/c/4df6e486fb59).

Like the other kernel patches here, they are GPL-2.0-only.
