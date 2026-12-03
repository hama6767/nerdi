local path = noctalia.expandPath("~/.config/niri/nerdi-opacity.kdl")
local groups = {
    {key="terminal", name="ターミナル", defaults={20,37}, pattern="(?i)^(kitty|nerdi-terminal|kitty-dropterm|kool-preview|Alacritty)$"},
    {key="firefox", name="Firefox / Brave / Zen", defaults={10,37}, pattern="(?i)^(firefox.*|org.mozilla.firefox|brave.*|zen(-.*)?)$"},
    {key="chrome", name="Chrome / Chromium / Vivaldi", defaults={10,28}, pattern="(?i)^(google-chrome.*|chromium.*|vivaldi.*|microsoft-edge.*)$"},
    {key="files", name="ファイラー", defaults={10,28}, pattern="(?i)^(dolphin|org.kde.dolphin|thunar|org.gnome.Nautilus)$"},
}
local presets = {{name="変更しない"}, {name="弱",passes=1,offset=2}, {name="標準",passes=2,offset=3}, {name="強",passes=2,offset=6}}
local selected, section, values, original = 1, 1, {}, nil
local bar, dock, barBlur, dockBlur, blur = 28, 32, true, true, {}
local busy, dirty, message = false, false, ""
local draw

local function percent(alpha)
    return math.max(0, math.min(80, math.floor((1 - alpha) * 100 + 0.5)))
end

local function shellValues()
    bar = percent(noctalia.getSetting("bar.main.background_opacity"))
    dock = percent(noctalia.getSetting("dock.background_opacity"))
    barBlur = noctalia.getSetting("bar.main.compositor_blur") == true
    dockBlur = noctalia.getSetting("dock.compositor_blur") == true
end

local function encode()
    local overrides, lines = {}, {}
    for _, group in ipairs(groups) do
        local v = values[group.key]
        if v[1] ~= group.defaults[1] or v[2] ~= group.defaults[2] then
            overrides[group.key] = {v[1], v[2]}
            for index=1,2 do
                table.insert(lines, string.format('window-rule {\n    match app-id="%s" is-active=%s\n    opacity %.2f\n}\n', group.pattern, index==1 and "true" or "false", 1-v[index]/100))
            end
        end
    end
    if next(blur) then overrides.blur = blur end
    if blur.windows ~= nil then
        table.insert(lines, 'window-rule { background-effect { blur ' .. tostring(blur.windows) .. '; }; }\n')
    end
    if blur.passes then
        table.insert(lines, string.format('blur { passes %d; offset %.1f; }\n', blur.passes, blur.offset))
    end
    return "// nerdi-opacity " .. noctalia.json.encode(overrides) .. "\n" .. table.concat(lines)
end

local function read()
    original = noctalia.readFile(path)
    local state = {}
    if original then
        local json = original:match("^// nerdi%-opacity ([^\n]+)\n")
        if not json then error("設定ファイルが別の形式です") end
        state = noctalia.json.decode(json)
    end
    for _, group in ipairs(groups) do
        local v = state[group.key] or group.defaults
        for i=1,2 do
            if type(v[i])~="number" or v[i]%1~=0 or v[i]<0 or v[i]>80 then error("透明度の値が不正です") end
        end
        values[group.key] = {v[1], v[2]}
    end
    blur = state.blur or {}
    if type(blur)~="table" or (blur.windows~=nil and type(blur.windows)~="boolean") then error("ブラー設定が不正です") end
    if blur.passes~=nil or blur.offset~=nil then
        if type(blur.passes)~="number" or blur.passes%1~=0 or blur.passes<1 or blur.passes>8
            or type(blur.offset)~="number" or blur.offset<0.1 or blur.offset>10 then error("ブラーの強さが不正です") end
    end
    shellValues()
end

local function changed()
    dirty=true; message=""; draw()
end

local function failed(detail)
    busy=false
    message="保存できませんでした。設定を開き直してください。"
    noctalia.log(tostring(detail))
    noctalia.notify("Appearance", tostring(detail))
    draw()
end

local function applyShell(changes, index)
    local item=changes[index]
    if not item then
        busy=false; dirty=false; message="保存しました"; draw(); return
    end
    if not noctalia.runAsync({"noctalia", "msg", "config-set", item[1], tostring(item[2])}, function(result)
        if result.exitCode~=0 then failed(result.stderr); return end
        applyShell(changes,index+1)
    end) then failed("Noctalia setting command failed to start") end
end

local function apply()
    if busy then return end
    local expected=original
    if noctalia.readFile(path)~=expected then failed("設定が別の操作で変更されました"); return end
    local changes={}
    for _, item in ipairs({{"bar.main.background_opacity",1-bar/100},{"dock.background_opacity",1-dock/100},
        {"bar.main.compositor_blur",barBlur},{"dock.compositor_blur",dockBlur}}) do
        local current=noctalia.getSetting(item[1])
        if (type(current)=="number" and math.abs(current-item[2])>0.0001)
            or (type(current)~="number" and current~=item[2]) then table.insert(changes,item) end
    end
    local updated=encode()
    busy=true; message=""; draw()
    if updated==expected then applyShell(changes,1); return end
    local operation=path..string.format(".%.0f-%d",noctalia.nowMs(),math.random(1000000000))
    local temp, check = operation..".tmp", operation..".check.kdl"
    local function cleanup() noctalia.removeFile(temp); noctalia.removeFile(check) end
    if not noctalia.writeFile(temp,updated)
        or not noctalia.writeFile(check,'include "config.kdl"\ninclude "'..temp:match('[^/]+$')..'"\n') then
        cleanup(); failed("設定の検証ファイルを作成できませんでした"); return
    end
    if not noctalia.runAsync({"niri", "validate", "-c", check}, function(result)
        noctalia.removeFile(check)
        if result.exitCode~=0 then cleanup(); failed(result.stderr); return end
        if noctalia.readFile(path)~=expected then cleanup(); failed("設定が別の操作で変更されました"); return end
        if expected and not noctalia.writeFile(path..".previous",expected) then cleanup(); failed("バックアップを保存できませんでした"); return end
        if not noctalia.renameFile(temp,path) then cleanup(); failed("設定を保存できませんでした"); return end
        original=updated
        applyShell(changes,1)
    end) then cleanup(); failed("Niriの設定検証を開始できませんでした") end
end

local function slider(key,label,value,set)
    return ui.column({key=key,gap=2}, {
        ui.row({justify="space_between",align="center"},{ui.label({text=label}),ui.label({text=tostring(value).."%",color="primary"})}),
        ui.slider({key=key.."-slider",min=0,max=80,step=1,value=value,enabled=not busy,onChange=function(raw)
            local n=tonumber(raw)
            if n then set(math.max(0,math.min(80,math.floor(n+0.5))));changed() end
        end}),
    })
end

local function toggle(key,label,value,set)
    return ui.row({key=key,align="center",justify="space_between"},{
        ui.label({text=label}),ui.toggle({checked=value,enabled=not busy,onChange=function(raw) set(raw=="true");changed() end}),
    })
end

draw=function()
    local group=groups[selected]
    local v=values[group.key] or group.defaults
    local content={}
    if section==1 then
        local names={};for _,item in ipairs(groups) do table.insert(names,item.name) end
        content={
            ui.select({key="app",options=names,selectedIndex=selected-1,enabled=not busy,onChange=function(index)
                local n=tonumber(index);if n and groups[n+1] then selected=n+1;draw() end
            end}),
            slider("active","選択中の透明度",v[1],function(n) values[group.key][1]=n end),
            slider("inactive","非選択中の透明度",v[2],function(n) values[group.key][2]=n end),
            ui.button({text="このアプリを初期値へ",enabled=not busy,onClick=function()
                values[group.key]={group.defaults[1],group.defaults[2]};changed()
            end}),
        }
    elseif section==2 then
        content={slider("bar","バーの透明度",bar,function(n) bar=n end),slider("dock","Dockの透明度",dock,function(n) dock=n end)}
    else
        local choices, presetIndex = {}, 0
        for i,preset in ipairs(presets) do
            table.insert(choices,preset.name)
            if blur.passes==preset.passes and blur.offset==preset.offset then presetIndex=i-1 end
        end
        if blur.passes and presetIndex==0 then table.insert(choices,"カスタム");presetIndex=#choices-1 end
        content={
            ui.label({text="ウィンドウのブラー"}),
            ui.select({key="window-blur",options={"変更しない","オン","オフ"},selectedIndex=blur.windows==nil and 0 or (blur.windows and 1 or 2),enabled=not busy,onChange=function(raw)
                local n=tonumber(raw)
                if n==0 then blur.windows=nil elseif n==1 then blur.windows=true elseif n==2 then blur.windows=false else return end
                changed()
            end}),
            toggle("bar-blur","バーのブラー",barBlur,function(n) barBlur=n end),
            toggle("dock-blur","Dockのブラー",dockBlur,function(n) dockBlur=n end),
            ui.label({text="ブラーの強さ"}),
            ui.select({key="strength",options=choices,selectedIndex=presetIndex,enabled=not busy,onChange=function(raw)
                local n=tonumber(raw);local preset=n and presets[n+1]
                if preset then blur.passes=preset.passes;blur.offset=preset.offset;changed() end
            end}),
        }
    end
    local tabs={}
    for i,name in ipairs({"アプリ","バー・Dock","ブラー"}) do
        table.insert(tabs,ui.button({key="section-"..i,text=name,selected=section==i,flexGrow=1,enabled=not busy,onClick=function() section=i;draw() end}))
    end
    panel.render(ui.column({gap=12},{
        ui.row({align="center",justify="space_between"},{
            ui.glyph({name="contrast",size=24,color="primary"}),
            ui.button({glyph="close",variant="ghost",enabled=not busy,onClick=function() panel.close() end}),
        }),
        ui.row({gap=6},tabs),
        ui.scroll({key="controls",gap=12,flexGrow=1},content),
        ui.label({text=message,color="on_surface_variant"}),
        ui.button({text=busy and "保存中…" or "適用",variant="primary",enabled=dirty and not busy,onClick=apply}),
    }))
end

function onOpen()
    if busy then draw();return end
    local ok,err=pcall(read)
    if not ok then noctalia.notify("Appearance",tostring(err));panel.close();return end
    busy=false;dirty=false;message="";draw()
end

function onConfigChanged()
    if not busy and not dirty then shellValues();draw() end
end
