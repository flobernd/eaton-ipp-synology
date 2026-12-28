#!/bin/bash

# Gives an administrator with a DSM session a key for 'ipp_web.py'.

keys=/var/packages/eaton-ipp/target/keys

user=$(/usr/syno/synoman/webman/modules/authenticate.cgi 2> /dev/null)
administrators=$(grep '^administrators:' /etc/group | cut -d ':' -f 3)

# The name of a domain group can hold spaces, so a list of names does not show where a name ends.
if ! id -G "$user" 2> /dev/null | tr ' ' '\n' | grep -qx "$administrators"; then
    printf 'Status: 403 Forbidden\r\nContent-Type: text/plain\r\n\r\nRefused.\n'
    exit
fi

# The name of a file in this folder is a key, and each account of the NAS can read the package folder.
umask 077
mkdir -p "$keys"
find "$keys" -type f -mmin +1 -delete
key=$(openssl rand -hex 32)
touch "$keys/$key"
printf 'Content-Type: text/plain\r\nCache-Control: no-store\r\n\r\n%s\n' "$key"
