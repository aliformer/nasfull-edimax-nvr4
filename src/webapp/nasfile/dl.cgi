#!/bin/sh
# nasfile/dl.cgi — download via CGI (large streams bypass PHP FastCGI).
# Params: file=<hex-utf8 full path> tok=<md5(sid)>. Same session auth as up.cgi.

PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
HEXAWK=/usr/webroot/nasfile/hexdec.awk

send() { printf 'Content-Type: application/json\n\n%s\n' "$1"; exit; }
fail() { send "{\"ok\":false,\"err\":\"$1\"}"; }

getp() { echo "$QUERY_STRING" | awk -F'&' -v p="$1" '{for(i=1;i<=NF;i++){n=index($i,"=");if(substr($i,1,n-1)==p){print substr($i,n+1);exit}}}'; }

SID=$(echo "$HTTP_COOKIE" | sed -n 's/.*PHPSESSID=\([0-9a-f]*\).*/\1/p')
[ -n "$SID" ] || fail "no session"
grep -q 'nasfile_ok' "/tmp/sess_$SID" 2>/dev/null || fail "not logged in"
TOKC=$(echo -n "$SID" | md5sum | cut -d' ' -f1)
[ "$TOKC" = "$(getp tok)" ] || fail "bad token"

F=$(echo "$(getp file)" | awk -f $HEXAWK)
case "$F" in
  /nas/public/*|/volume1/*|/volume2/*) ;;
  *) fail "path outside allowed roots" ;;
esac
echo "$F" | grep -q '\.\.' && fail "bad path"
[ -f "$F" ] || fail "file not found"

SZ=$(wc -c < "$F")
NAME=$(basename "$F" | sed 's/["\r\n]//g')

printf 'Content-Type: application/octet-stream\n'
printf 'Content-Disposition: attachment; filename="%s"\n' "$NAME"
printf 'Content-Length: %s\n' "$SZ"
printf '\n'
cat "$F"
