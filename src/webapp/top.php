<script language="javascript">
<!--
	function logout(){
		self.location.href="<?=$img?>function.php?boot_type=logout";
	}
//-->
</script>
<?php
/* nasfull: replacement for the stock image-based header/menu (top.php).
   Same navigation targets and language strings, rendered as text tabs. */
$admin_nav = ($_SESSION["admin"] == "1");
$cur_page  = basename($_SERVER["PHP_SELF"]);
$nav_items = array(
  array("Step1.php",        "Title_img2"),
  array("CameraSetup.php",  "AD_Setup_CS"),
  array("Adv1.php",         "AD_Setup_NS"),
  array("RecordingSetup.php","AD_Setup_RS"),
  array("Playback.php",     "AD_Setup_PB"),
  array("System.php",       "AD_Setup_SS"),
  array("Event.php",        "AD_Setup_ES"),
  array("User.php",         "AD_Setup_UM"),
  array("SystemInfo.php",   "AD_Setup_SI"),
);
?>
<div class="nv-top">
  <div class="nv-brand">Edimax <b>NVR</b></div>
  <div class="nv-tabs">
<?php
foreach ($nav_items as $it) {
    if (!$admin_nav && $it[0] != "Playback.php") continue;
    $label = isset($language[$it[1]]) ? $language[$it[1]] : $it[0];
    $cls   = ($cur_page == $it[0]) ? "nv-tab on" : "nv-tab";
    echo '<a class="' . $cls . '" href="' . $img . $it[0] . '">' . htmlspecialchars($label) . "</a>\n";
}
?>
  </div>
  <a class="nv-exit" href="#" onclick="logout(); return false;"><?=isset($language["logout"])?$language["logout"]:"Logout"?></a>
</div>
<div class="nv-crumb">Home
<?php
foreach ($nav_items as $it) {
    if ($cur_page == $it[0]) {
        $label = isset($language[$it[1]]) ? $language[$it[1]] : $it[0];
        echo ' <span>&rsaquo;</span> <b>' . htmlspecialchars($label) . '</b>';
    }
}
?>
</div>
