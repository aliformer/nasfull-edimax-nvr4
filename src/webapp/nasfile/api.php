<?php
/* nasfile/api.php — backend for the nasfile file manager.
 * Target: PHP 4.4.7 (cgi-fcgi) on the Edimax NVR-4.
 * PHP4-safe: no json extension, no SPL, explicit $_GET/$_POST/$_SESSION only
 * (register_globals may be ON in PHP4 — never rely on bare variables).
 */

error_reporting(E_ERROR | E_WARNING | E_PARSE);
@ini_set('display_errors', '0');
ob_start();                       /* swallow the eaccelerator warning etc. */

if (!function_exists('stripslashes_deep')) {
    function stripslashes_deep($v) {
        return is_array($v) ? array_map('stripslashes_deep', $v) : stripslashes($v);
    }
}
if (get_magic_quotes_gpc()) {
    $_GET = stripslashes_deep($_GET);
    $_POST = stripslashes_deep($_POST);
}

session_start();

/* browsable roots — extend once the storage wizard creates the volumes */
$ROOTS = array('/nas/public', '/volume1', '/volume2');
$USER_CONF = '/nas/conf/user.conf';

/* ---------------- tiny JSON emitter (PHP4 has no json_encode) --------- */
function json_escape($s) {
    $s = str_replace('\\', '\\\\', $s);
    $s = str_replace('"', '\"', $s);
    $s = str_replace("\n", '\\n', $s);
    $s = str_replace("\r", '\\r', $s);
    $s = str_replace("\t", '\\t', $s);
    return $s;
}
function json_val($v) {
    if (is_array($v)) {
        $out = array();
        $is_list = true;
        $i = 0;
        foreach ($v as $k => $unused) { if ($k !== $i++) { $is_list = false; break; } }
        foreach ($v as $k => $val) {
            $out[] = ($is_list ? '' : '"' . json_escape($k) . '":') . json_val($val);
        }
        return $is_list ? '[' . implode(',', $out) . ']'
                        : '{' . implode(',', $out) . '}';
    }
    if (is_bool($v)) return $v ? 'true' : 'false';
    if (is_null($v)) return 'null';
    if (is_int($v) || is_float($v)) return (string)$v;
    return '"' . json_escape((string)$v) . '"';
}
function json_reply($arr) {
    while (ob_get_level()) { ob_end_clean(); }
    header('Content-Type: application/json');
    header('Cache-Control: no-store');
    echo json_val($arr);
    exit;
}
function json_fail($msg) {
    json_reply(array('ok' => false, 'err' => $msg));
}

/* ---------------- auth ----------------------------------------------- */
function check_login($user, $pass) {
    global $USER_CONF;
    $lines = @file($USER_CONF);
    if (!$lines) return false;
    foreach ($lines as $line) {
        $p = explode(':', trim($line));
        if (count($p) >= 4 && $p[0] === $user && $p[3] === $pass) return true;
    }
    return false;
}
function logged_in() {
    return !empty($_SESSION['nasfile_ok']);
}
function require_login() {
    if (!logged_in()) json_fail('not logged in');
    /* lightweight CSRF token for state-changing ops; whoami bootstraps it */
    $op = isset($_POST['op']) ? $_POST['op'] : (isset($_GET['op']) ? $_GET['op'] : '');
    if ($op === 'whoami' || $op === 'logout') return;
    $t = md5(session_id());
    $got = isset($_POST['tok']) ? $_POST['tok'] : (isset($_GET['tok']) ? $_GET['tok'] : '');
    if ($got !== $t) json_fail('bad token');
}

/* ---------------- path helpers ---------------------------------------- */
function normalize_root($root) {
    $r = @realpath($root);
    return $r ? $r : false;
}
function under_root($path, $root) {
    $p = @realpath($path);
    $r = @realpath($root);
    if (!$r) return false;
    if (!$p) { /* target may not exist yet — check nearest existing parent */
        $parent = dirname($path);
        while ($parent !== '/' && !file_exists($parent)) $parent = dirname($parent);
        $p = @realpath($parent);
        if (!$p) return false;
        return $p === $r || strpos($p . '/', $r . '/') === 0;
    }
    return $p === $r || strpos($p . '/', $r . '/') === 0;
}
function safe_path($path) {
    global $ROOTS;
    foreach ($ROOTS as $root) {
        if (under_root($path, $root)) return true;
    }
    return false;
}

/* ---------------- ops -------------------------------------------------- */
$op = isset($_POST['op']) ? $_POST['op'] : (isset($_GET['op']) ? $_GET['op'] : '');

if ($op === 'login') {
    $u = isset($_POST['user']) ? $_POST['user'] : '';
    $p = isset($_POST['pass']) ? $_POST['pass'] : '';
    if (check_login($u, $p)) {
        $_SESSION['nasfile_ok'] = true;
        $_SESSION['nasfile_user'] = $u;
        json_reply(array('ok' => true, 'user' => $u, 'tok' => md5(session_id()),
                         'roots' => $ROOTS));
    }
    json_fail('wrong user or password');
}
if ($op === 'logout') {
    $_SESSION = array();
    @session_destroy();
    json_reply(array('ok' => true));
}

require_login();

if ($op === 'whoami') {
    json_reply(array('ok' => true, 'user' => $_SESSION['nasfile_user'],
                     'tok' => md5(session_id()), 'roots' => $ROOTS));
}

if ($op === 'list') {
    $dir = isset($_GET['dir']) ? $_GET['dir'] : '';
    if (!$dir || !safe_path($dir)) json_fail('path outside allowed roots');
    if (!is_dir($dir)) json_fail('directory does not exist (set up disks or create it)');
    $dirs = array(); $files = array();
    $h = @opendir($dir);
    if (!$h) json_fail('cannot open directory');
    while (($name = readdir($h)) !== false) {
        if ($name === '.' || $name === '..') continue;
        $full = rtrim($dir, '/') . '/' . $name;
        $e = array('name' => $name, 'size' => 0, 'mtime' => 0, 'isdir' => false);
        if (is_dir($full)) { $e['isdir'] = true; $e['mtime'] = @filemtime($full); $dirs[] = $e; }
        else { $e['size'] = (int)@filesize($full); $e['mtime'] = @filemtime($full); $files[] = $e; }
    }
    closedir($h);
    json_reply(array('ok' => true, 'dir' => $dir, 'dirs' => $dirs, 'files' => $files));
}

if ($op === 'download') {
    $f = isset($_GET['file']) ? $_GET['file'] : '';
    if (!$f || !safe_path($f) || !is_file($f)) { header('HTTP/1.0 404 Not Found'); exit; }
    while (ob_get_level()) { ob_end_clean(); }
    @set_time_limit(0);
    header('Content-Type: application/octet-stream');
    header('Content-Disposition: attachment; filename="' . str_replace('"', '_', basename($f)) . '"');
    header('Content-Length: ' . filesize($f));
    header('Cache-Control: no-store');
    $h = @fopen($f, 'rb');
    if (!$h) { header('HTTP/1.0 500 Internal Server Error'); exit; }
    while (!feof($h)) {
        echo fread($h, 65536);
        flush();
    }
    fclose($h);
    exit;
}

if ($op === 'upchunk') {
    $dir = isset($_POST['dir']) ? $_POST['dir'] : '';
    $name = isset($_POST['name']) ? basename($_POST['name']) : '';
    $idx = isset($_POST['idx']) ? (int)$_POST['idx'] : -1;
    $last = isset($_POST['last']) ? (int)$_POST['last'] : 0;
    if (!$dir || !safe_path(rtrim($dir, '/') . '/' . $name)) json_fail('bad target path');
    if (!is_dir($dir)) json_fail('target directory does not exist');
    if ($idx < 0 || !$name) json_fail('missing chunk params');
    if (!isset($_FILES['f']) || !is_uploaded_file($_FILES['f']['tmp_name'])) json_fail('no upload data');
    $dest = rtrim($dir, '/') . '/' . $name;
    $part = $dest . '.nasfile_part';
    if ($idx === 0 && file_exists($part)) @unlink($part);   /* fresh start */
    $chunk = $_FILES['f']['tmp_name'];
    $src = @fopen($chunk, 'rb');
    $dst = @fopen($part, $idx === 0 ? 'wb' : 'ab');
    if (!$src || !$dst) { if ($src) fclose($src); if ($dst) fclose($dst); json_fail('cannot write to target'); }
    while (!feof($src)) fwrite($dst, fread($src, 65536));
    fclose($src); fclose($dst);
    @unlink($chunk);
    if ($last) {
        if (file_exists($dest) && !@unlink($dest)) json_fail('cannot replace existing file');
        if (!@rename($part, $dest)) json_fail('finalize failed');
        clearstatcache();
        json_reply(array('ok' => true, 'done' => true, 'size' => (int)@filesize($dest)));
    }
    json_reply(array('ok' => true));
}

if ($op === 'mkdir') {
    $dir = isset($_POST['dir']) ? $_POST['dir'] : '';
    $name = isset($_POST['name']) ? basename($_POST['name']) : '';
    if (!$dir || !$name) json_fail('missing params');
    $new = rtrim($dir, '/') . '/' . $name;
    if (!safe_path($new)) json_fail('path outside allowed roots');
    if (file_exists($new)) json_fail('already exists');
    if (!@mkdir($new, 0755)) json_fail('mkdir failed');
    json_reply(array('ok' => true));
}

if ($op === 'delete') {
    $p = isset($_POST['path']) ? $_POST['path'] : '';
    if (!$p || !safe_path($p)) json_fail('path outside allowed roots');
    if (is_dir($p)) {
        if (!recursive_delete($p)) json_fail('delete failed (dir not empty?)');
    } else {
        if (!@unlink($p)) json_fail('unlink failed');
    }
    json_reply(array('ok' => true));
}

if ($op === 'rename') {
    $from = isset($_POST['from']) ? $_POST['from'] : '';
    $to = isset($_POST['to']) ? basename($_POST['to']) : '';
    if (!$from || !$to) json_fail('missing params');
    $new = dirname($from) . '/' . $to;
    if (!safe_path($from) || !safe_path($new)) json_fail('path outside allowed roots');
    if (file_exists($new)) json_fail('target name already exists');
    if (!@rename($from, $new)) json_fail('rename failed');
    json_reply(array('ok' => true));
}

json_fail('unknown operation');

/* ---------------- helpers defined after use (PHP4 hoists functions) --- */
function recursive_delete($dir) {
    $h = @opendir($dir);
    if (!$h) return false;
    $ok = true;
    while (($name = readdir($h)) !== false) {
        if ($name === '.' || $name === '..') continue;
        $full = rtrim($dir, '/') . '/' . $name;
        if (is_dir($full)) { if (!recursive_delete($full)) $ok = false; }
        else { if (!@unlink($full)) $ok = false; }
    }
    closedir($h);
    if ($ok && !@rmdir($dir)) $ok = false;
    return $ok;
}
