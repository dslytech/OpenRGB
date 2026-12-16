import io
p = 'qt/OpenRGBDialog/OpenRGBDialog.cpp'
s = io.open(p, encoding='utf-8', newline='').read()
nl = '\r\n' if '\r\n' in s else '\n'
anchor = 'ui->setupUi(this);'
assert s.count(anchor) == 1
code = r'''

    /* LED BE/KI gomb */
    {
        struct LedState
        {
            int                     mode;
            unsigned int            color_mode;
            std::vector<RGBColor>   leds;
            std::vector<RGBColor>   mode_colors;
        };
        static std::map<std::string, LedState> saved;
        static const char* names[9] = {"MIND", "RAM", "Videokartya", "SSD", "Alaplap", "Cimezheto 1", "Cimezheto 2", "RGB 1", "RGB 2"};
        static const int   types[9] = {-1, DEVICE_TYPE_DRAM, DEVICE_TYPE_GPU, DEVICE_TYPE_STORAGE,
                                        DEVICE_TYPE_MOTHERBOARD, DEVICE_TYPE_MOTHERBOARD, DEVICE_TYPE_MOTHERBOARD,
                                        DEVICE_TYPE_MOTHERBOARD, DEVICE_TYPE_MOTHERBOARD};
        static bool off[9] = {};
        static std::map<std::string, std::vector<RGBColor>> zone_saved;
        static std::map<std::string, int> board_mode;
        QGridLayout* row = new QGridLayout();
        std::vector<QPushButton*> buttons;
        for(int i = 0; i < 9; i++)
        {
            QString label = QString(names[i]);
            if(i == 2) label = QString::fromUtf8("Vide\xc3\xb3k\xc3\xa1rtya");
            if(i == 5) label = QString::fromUtf8("C\xc3\xadmezhet\xc5\x91 1");
            if(i == 6) label = QString::fromUtf8("C\xc3\xadmezhet\xc5\x91 2");
            QPushButton* button = new QPushButton(label + " KI", ui->MainButtonsFrame);
            button->setProperty("label", label);
            row->addWidget(button, i / 5, i % 5);
            buttons.push_back(button);
        }
        ui->gridLayout_5->addLayout(row, 1, 0, 1, 7);

        for(int group = 0; group < 9; group++)
        {
        connect(buttons[group], &QPushButton::clicked, this, [group, buttons]()
        {
            bool turn_off = !off[group];
            for(RGBController* dev : ResourceManager::get()->GetRGBControllers())
            {
                if(dev->GetModeCount() == 0) continue;
                if(types[group] >= 0 && (int)dev->GetDeviceType() != types[group]) continue;
                std::string key = dev->GetName() + "|" + dev->GetLocation();

                /* alaplap: zonankent (alaplap / cimezheto fejlec / RGB fejlec) */
                if(dev->GetDeviceType() == DEVICE_TYPE_MOTHERBOARD && dev->GetZoneCount() > 0)
                {
                    int fixed = -1;
                    for(const char* wanted : {"Static", "Direct"})
                        for(unsigned int m = 0; m < dev->GetModeCount() && fixed < 0; m++)
                            if(dev->GetModeName(m) == wanted) fixed = (int)m;
                    if(fixed >= 0)
                    {
                        auto category = [dev](unsigned int z)
                        {
                            std::string n = dev->GetZoneName(z);
                            if(n.find("Addressable Header 1") != std::string::npos) return 5;
                            if(n.find("Addressable Header 2") != std::string::npos) return 6;
                            if(n.find("RGB LED 1") != std::string::npos) return 7;
                            if(n.find("RGB LED 2") != std::string::npos) return 8;
                            return 4;
                        };
                        int active = dev->GetActiveMode();
                        if(active != fixed)
                        {
                            board_mode[key] = active;
                            bool per_led = (dev->GetModeColorMode(active) == MODE_COLORS_PER_LED);
                            dev->SetActiveMode(fixed);
                            if(!per_led)
                                for(unsigned int z = 0; z < dev->GetZoneCount(); z++)
                                    dev->SetAllZoneColors((int)z, off[category(z)] ? 0 : ToRGBColor(255, 255, 255));
                        }
                        for(unsigned int z = 0; z < dev->GetZoneCount(); z++)
                        {
                            int cat = category(z);
                            if(group != 0 && cat != group) continue;
                            RGBColor* ptr = dev->GetZoneColorsPointer(z);
                            unsigned int count = dev->GetZoneLEDsCount(z);
                            if(!ptr || count == 0) continue;
                            std::string zkey = key + "#" + std::to_string(z);
                            bool dark = true;
                            for(unsigned int i = 0; i < count; i++) dark = dark && (ptr[i] == 0);
                            if(turn_off)
                            {
                                if(!dark) zone_saved[zkey].assign(ptr, ptr + count);
                                dev->SetAllZoneColors((int)z, 0);
                            }
                            else
                            {
                                auto found = zone_saved.find(zkey);
                                if(found != zone_saved.end())
                                    for(unsigned int i = 0; i < count && i < found->second.size(); i++)
                                        ptr[i] = found->second[i];
                                else
                                    dev->SetAllZoneColors((int)z, ToRGBColor(255, 255, 255));
                            }
                        }
                        /* ha minden alaplapi resz vilagit, a regi effekt visszaall */
                        bool others_off = false;
                        for(int c = 4; c <= 8; c++)
                            if(c != group && group != 0) others_off = others_off || off[c];
                        if(!turn_off && !others_off && board_mode.count(key))
                        {
                            int old_mode = board_mode[key];
                            if(dev->GetModeColorMode(old_mode) != MODE_COLORS_PER_LED && dev->GetModeName(old_mode) != "Off")
                                dev->SetActiveMode(old_mode);
                        }
                        dev->UpdateMode();
                        dev->UpdateLEDs();
                        continue;
                    }
                }

                if(turn_off)
                {
                    LedState st;
                    st.mode       = dev->GetActiveMode();
                    st.color_mode = dev->GetModeColorMode(st.mode);
                    RGBColor* ptr = dev->GetColorsPointer();
                    if(ptr) st.leds.assign(ptr, ptr + dev->GetLEDCount());
                    for(unsigned int i = 0; i < dev->GetModeColorsCount(st.mode); i++)
                        st.mode_colors.push_back(dev->GetModeColor(st.mode, i));
                    /* mar sotet eszkoz allapotat nem irjuk felul */
                    bool dark = true;
                    if(st.color_mode == MODE_COLORS_PER_LED)
                        for(RGBColor c : st.leds) dark = dark && (c == 0);
                    else if(st.color_mode == MODE_COLORS_MODE_SPECIFIC)
                        for(RGBColor c : st.mode_colors) dark = dark && (c == 0);
                    else
                        dark = (dev->GetModeName(st.mode) == "Off");
                    if(!dark) saved[key] = st;

                    int target = -1;
                    for(const char* wanted : {"Off", "Direct", "Static"})
                    {
                        for(unsigned int m = 0; m < dev->GetModeCount() && target < 0; m++)
                            if(dev->GetModeName(m) == wanted) target = (int)m;
                    }
                    if(target < 0) target = st.mode;
                    dev->SetActiveMode(target);
                    for(unsigned int i = 0; i < dev->GetModeColorsCount(target); i++)
                        dev->SetModeColor(target, i, 0);
                    dev->SetAllColors(0);
                    dev->UpdateMode();
                    dev->UpdateLEDs();
                }
                else
                {
                    bool lit = false;
                    auto it = saved.find(key);
                    if(it != saved.end())
                    {
                        LedState& st = it->second;
                        std::string name = dev->GetModeName(st.mode);
                        if(st.color_mode == MODE_COLORS_PER_LED)
                            for(RGBColor c : st.leds) lit = lit || (c != 0);
                        else if(st.color_mode == MODE_COLORS_MODE_SPECIFIC)
                            for(RGBColor c : st.mode_colors) lit = lit || (c != 0);
                        else
                            lit = (name != "Off");
                        if(lit)
                        {
                            dev->SetActiveMode(st.mode);
                            for(unsigned int i = 0; i < st.mode_colors.size() && i < dev->GetModeColorsCount(st.mode); i++)
                                dev->SetModeColor(st.mode, i, st.mode_colors[i]);
                            RGBColor* ptr = dev->GetColorsPointer();
                            if(ptr)
                                for(unsigned int i = 0; i < st.leds.size() && i < dev->GetLEDCount(); i++)
                                    ptr[i] = st.leds[i];
                        }
                    }
                    if(!lit)
                    {
                        /* nincs mentett szin: feher */
                        for(const char* wanted : {"Static", "Direct"})
                        {
                            for(unsigned int m = 0; m < dev->GetModeCount() && !lit; m++)
                            {
                                if(dev->GetModeName(m) != wanted) continue;
                                dev->SetActiveMode((int)m);
                                for(unsigned int i = 0; i < dev->GetModeColorsCount(m); i++)
                                    dev->SetModeColor(m, i, ToRGBColor(255, 255, 255));
                                dev->SetAllColors(ToRGBColor(255, 255, 255));
                                lit = true;
                            }
                        }
                    }
                    int mode = dev->GetActiveMode();
                    if(dev->GetModeFlags(mode) & MODE_FLAG_HAS_BRIGHTNESS)
                        dev->SetModeBrightness(mode, dev->GetModeBrightnessMax(mode));
                    dev->UpdateMode();
                    dev->UpdateLEDs();
                }
            }
            off[group] = turn_off;
            for(int i = 0; i < 9; i++)
            {
                if(group == 0) off[i] = turn_off;
                buttons[i]->setText(buttons[i]->property("label").toString() + (off[i] ? " BE" : " KI"));
            }
        });
        }
    }
'''.replace('\n', nl)
s = s.replace(anchor, anchor + code)
s = '#include <map>' + nl + '#include <QPushButton>' + nl + '#include <QGridLayout>' + nl + s
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('patch ok')
