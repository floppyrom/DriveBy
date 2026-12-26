# Krill's Loader, repository version 194

Source: CSDb release 226124 ("Krill's Loader, Repository Version 194"); `tools/setup.sh` fetches
it (checked by SHA-256) and unpacks it into `.tools/krill`. Credit: Loader by Krill (Gunnar
Ruthenberg). License: `LICENSE.txt`.

`tools/setup.sh` builds cc1541 (the D81 images) and TSCrunch (the packer) from its tools. The
loader itself is not built.

Wulf64 handles the transfers after the boot file, including the film's
three disk streams. Its protocol builds on Krill's 2bit+ATN transfer and
his `sendbyte` and `getbyte` routines. See the Wulf64 source headers.
