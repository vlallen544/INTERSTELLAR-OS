-- Interstellar OS: appearance only. User bindings and layout are preserved.
local active = { colors = { "rgba(D98A45ff)", "rgba(F0B875cc)" }, angle = 45 }
local inactive = "rgba(34313Abb)"
hl.config({
  general = { gaps_in = 6, gaps_out = 12, border_size = 1,
    col = { active_border = active, inactive_border = inactive } },
  decoration = { rounding = 16,
    shadow = { enabled = true, range = 12, render_power = 3, color = "rgba(D98A4518)" },
    blur = { enabled = true, size = 3, passes = 1, vibrancy = 0.08 } },
  group = { col = { border_active = active, border_inactive = inactive } },
})
-- Short fades use Omarchy's existing curves and honor its animations toggle.
hl.animation({ leaf = "border", enabled = true, speed = 2, bezier = "easeOutQuint" })
hl.animation({ leaf = "fade", enabled = true, speed = 2, bezier = "quick" })
