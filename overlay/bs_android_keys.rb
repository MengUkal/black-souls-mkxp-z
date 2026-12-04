# BLACK SOULS on a handheld: keep "cancel" and "menu" apart.
#
# The game opens the map menu with the same RGSS button that cancels
# (Scene_Map#update_call_menu tests Input.trigger?(:B)), so every cancel press
# on the map would also open the menu.  The runtime's keycode patch sends the
# handheld's B button as the X key and the menu keys (Y / Start / Select) as
# Escape; both are bound to RGSS "B", so the only way to tell them apart is the
# raw keyboard state.  While Scene_Map#update_call_menu runs, a "B" trigger
# therefore only counts when Escape is the key that is down.
#
# The on-screen virtual gamepad (phones) speaks the same keys: its 菜单 button
# sends Escape and its 取消 button the X key (see TOUCH_BUTTONS in
# tools/patch_apk.py), so nothing here has to tell devices apart.
#
# mkxp-z runs this file as a preload script (see mkxp.json next to it), i.e.
# before the game's own scripts, so Scene_Map does not exist yet: the patch
# waits until the game defines update_call_menu and wraps it right there.
# Both steps write one line to the log (System.puts -> "adb logcat -s mkxp"),
# which is the only way to tell a silently ignored preload from a working one:
# the runtime swallows exceptions raised by preload scripts.

module BS
  MENU_SCANCODE = 41 # SDL_SCANCODE_ESCAPE in Input.raw_key_states

  module_function

  def menu_key_down?
    states = Input.raw_key_states
    states.length > MENU_SCANCODE && states[MENU_SCANCODE]
  end
end

module Input
  class << self
    alias bs_physical_trigger? trigger?
  end

  # Differs from the original only for :B, and only while the map scene asks.
  def self.trigger?(key)
    if key == :B && Thread.current[:bs_menu_key_only]
      return bs_physical_trigger?(:B) && BS.menu_key_down?
    end
    bs_physical_trigger?(key)
  end
end

module BSMenuKeyHook
  def method_added(name)
    super
    return unless name == :update_call_menu && self.name == "Scene_Map"
    return if @bs_menu_key_patching

    @bs_menu_key_patching = true # define_method below fires method_added again
    alias_method :bs_original_update_call_menu, :update_call_menu
    define_method(:update_call_menu) do
      Thread.current[:bs_menu_key_only] = true
      begin
        bs_original_update_call_menu
      ensure
        Thread.current[:bs_menu_key_only] = nil
      end
    end
    @bs_menu_key_patching = false
    System.puts "bs_android_keys: Scene_Map#update_call_menu wrapped (menu = Escape key only)"
  end
end

Module.prepend(BSMenuKeyHook)
System.puts "bs_android_keys: loaded"
