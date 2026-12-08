#!/bin/sh
# ============================================================
# nasfull mod - enable full NAS services on Edimax NVR-4
# Samba (guest shares) always on; iTunes/DAAP + UPnP-AV gated
# by ITUNES_SERVER=yes / UPNP_SERVER=yes in /nas/conf/setup.conf
# ============================================================
# /var/log is a symlink to /etc/log (jffs2); create the dir before the
# exec redirect below, or the whole script dies silently
mkdir -p /etc/log 2>/dev/null
LOG=/var/log/nasfull.log
exec >> "$LOG" 2>&1

echo "=== nasfull mod started $(date) ==="

# give /etc (md0 or mtdblock3) and volumes time to mount
sleep 30

mkdir -p /etc/samba /usr/share/mt-daapd/admin-root /var/cache/mt-daapd /var/log
touch /etc/samba/smbpasswd

# smbpasswd's compiled-in config path is /etc/config/smb.conf; smbd's compiled-in
# private dir is /etc/config/private (secrets.tdb)
mkdir -p /etc/config/private /var/locks /var/lib/samba
ln -sf /etc/samba/smb.conf /etc/config/smb.conf

# install binaries to their "expected" original locations so the
# existing web UI code (confrenew.php HUP / usr/sbin paths) works
cp -f /nasfull/smbd /nasfull/nmbd /usr/sbin/ 2>/dev/null
cp -f /nasfull/libiconv.so.2 /lib/ 2>/dev/null
cp -f /nasfull/libuniversalchardet.so /lib/ 2>/dev/null

# device hostname from the vctl info file, fallback constant
NVHOST=$(awk 'NR==1{print $1}' /tmp/.sys_vctl_info 2>/dev/null | head -c 32)
[ -z "$NVHOST" ] && NVHOST=NVR400

# the original NAS firmware converts SECURITY=user to share (see init.php);
# do the same so guest shares work alongside user accounts
sed -i 's/SECURITY=user/SECURITY=share/' /nas/conf/setup.conf 2>/dev/null

# --- sync web users (user.conf, plaintext) into the Samba account db ---
# user.conf format: name:comment:type:password:extra
if [ ! -s /etc/samba/smbpasswd ]; then
	: > /etc/samba/smbpasswd
	while IFS= read -r u_line; do
		[ -z "$u_line" ] && continue
		u_name=$(printf '%s' "$u_line" | cut -d: -f1)
		u_pwd=$(printf '%s' "$u_line" | cut -d: -f4)
		[ -z "$u_name" ] && continue
		printf '%s\n%s\n' "$u_pwd" "$u_pwd" | LD_LIBRARY_PATH=/nasfull /nasfull/smbpasswd -s -a "$u_name" > /dev/null 2>&1 \
			&& echo "samba account added: $u_name"
	done < /nas/conf/user.conf
fi

# --- generate smb.conf from the device's own share/user config ---
(cd /usr/webroot && /nas/app/lighttpd/php-fcgi/bin/php -q /usr/webroot/cgi-bin/confrenew.php) 
if [ ! -s /etc/samba/smb.conf ]; then
	echo "php conf generation failed, using fallback config"
	cp -f /nasfull/smb.conf /etc/samba/smb.conf
fi

# --- start Samba (guest-accessible shares managed by web UI) ---
if ! pidof smbd > /dev/null; then
	echo "starting smbd/nmbd"
	/usr/sbin/smbd -D -s /etc/samba/smb.conf
	/usr/sbin/nmbd -D -s /etc/samba/smb.conf
else
	echo "smbd already running"
fi

# --- iTunes / DAAP media server (mt-daapd) ---
if grep -q "^ITUNES_SERVER=yes" /nas/conf/setup.conf 2>/dev/null; then
	if ! pidof mt-daapd > /dev/null; then
		cp -f /nasfull/mt-daapd-admin-root/* /usr/share/mt-daapd/admin-root/
		cat > /etc/mt-daapd.conf <<EOF
web_root		/usr/share/mt-daapd/admin-root
port			3689
admin_pw		mt-daapd
db_dir			/var/cache/mt-daapd
mp3_dir			/volume1
servername		$NVHOST
runas			root
extensions		.mp3,.m4a,.m4p,.aac,.ogg
logfile			/var/log/mt-daapd.log
rescan_interval	30
always_scan		1
scan_type		1
EOF
		echo "starting mt-daapd"
		LD_LIBRARY_PATH=/nasfull /nasfull/mt-daapd -c /etc/mt-daapd.conf &
	else
		echo "mt-daapd already running"
	fi
fi

# --- UPnP-AV media server (ushare) ---
if grep -q "^UPNP_SERVER=yes" /nas/conf/setup.conf 2>/dev/null; then
	if ! pidof ushare > /dev/null; then
		echo "starting ushare"
		LD_LIBRARY_PATH=/nasfull /nasfull/ushare \
			--name=$NVHOST --interface=eth0 --port=49200 \
			--content=/volume1,/volume2 &
	else
		echo "ushare already running"
	fi
fi

echo "=== nasfull mod done $(date) ==="
