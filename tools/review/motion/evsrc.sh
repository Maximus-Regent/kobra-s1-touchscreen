f=$(find /home/z/lvglbuild-work -name lv_evdev.c 2>/dev/null | head -1); echo $f
grep -n "continue_reading\|while(read\|BTN_TOUCH\|data->state\|ABS_MT_TRACKING_ID" $f
v=$(find /home/z/lvglbuild-work -name lv_version.h | head -1); grep -n "define LVGL_VERSION_M" $v
i=$(find /home/z/lvglbuild-work -path "*indev/lv_indev.c" | head -1); echo $i
grep -n "static lv_result_t send_event\|lv_indev_send_event(indev, code\|LV_EVENT_PRESSED, indev_act\|send_event(LV_EVENT_PRESSED" $i | head
