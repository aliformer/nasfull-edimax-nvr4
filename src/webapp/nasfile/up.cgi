#!/bin/sh
# nasfile/up.cgi — raw-body upload receiver (busybox-sh CGI).
# Uses only applets verified present on the NVR-4: sed awk grep dd cat rm mv
# wc ls head basename dirname md5sum (no tr/base64/stat — absent from busybox).
#
# Why CGI: PHP 4.4.7 FastCGI shares long-lived children; CGI processes exit
# after each request, so wedged state cannot accumulate.
#
# Params (query string): path=<hex-utf8 full dest> idx=<n> last=<0|1> tok=<md5(sid)>
# Auth: PHPSESSID cookie -> /tmp/sess_<id> must contain nasfile_ok.
# Body: raw file bytes on stdin (CONTENT_LENGTH) — no multipart.

PATH=/usr/sbin:/usr/bin:/sbin:/bin
export PATH
HEXAWK=/usr/webroot/nasfile/hexdec.awk

send() { printf 'Content-Type: application/json\n\n%s\n' "$1"; exit; }
fail() { send "{\"ok\":false,\"err\":\"$1\"}"; }

getp() { echo "$QUERY_STRING" | awk -F'&' -v p="$1" '{for(i=1;i<=NF;i++){n=index($i,"=");if(substr($i,1,n-1)==p){print substr($i,n+1);exit}}}'; }

# ---- auth ----------------------------------------------------------------
SID=$(echo "$HTTP_COOKIE" | sed -n 's/.*PHPSESSID=\([0-9a-f]*\).*/\1/p')
[ -n "$SID" ] || fail "no session"
grep -q 'nasfile_ok' "/tmp/sess_$SID" 2>/dev/null || fail "not logged in"
TOKC=$(echo -n "$SID" | md5sum | cut -d' ' -f1)
[ "$TOKC" = "$(getp tok)" ] || fail "bad token"

# ---- params + validation ---------------------------------------------------
DEST=$(echo "$(getp path)" | awk -f $HEXAWK)
case "$DEST" in
  /nas/public/*|/volume1/*|/volume2/*) ;;
  *) fail "path outside allowed roots" ;;
esac
echo "$DEST" | grep -q '\.\.' && fail "bad path"
DIR=$(dirname "$DEST")
[ -d "$DIR" ] || fail "target directory does not exist"

# ---- receive body ----------------------------------------------------------
LEN=${CONTENT_LENGTH:-0}
[ "$LEN" -gt 0 ] 2>/dev/null || fail "empty body"
TMP="/dev/shm/nasfile_chunk.$$"
BLK=$((LEN / 4096))
REM=$((LEN % 4096))
dd bs=4096 count=$BLK of=$TMP 2>/dev/null
if [ "$REM" -gt 0 ]; then
  dd bs=1 count=$REM of=$TMP.r 2>/dev/null
  cat $TMP.r >> $TMP 2>/dev/null
  rm -f $TMP.r
fi
RCVD=$(echo $(wc -c < $TMP))
[ "$RCVD" = "$LEN" ] || { rm -f $TMP; fail "truncated body"; }

PART="$DEST.nasfile_part"
[ "$(getp idx)" = "0" ] && rm -f $PART
cat $TMP >> $PART
rm -f $TMP

# ---- finalize --------------------------------------------------------------
if [ "$(getp last)" = "1" ]; then
  rm -f $DEST
  mv -f $PART $DEST || fail "finalize failed"
  send "{\"ok\":true,\"done\":true,\"size\":$(wc -c < $DEST)}"
fi
send "{\"ok\":true,\"size\":$RCVD}"
