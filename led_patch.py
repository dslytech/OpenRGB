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
        static const char* names[5] = {"MIND", "RAM", "Videokartya", "SSD", "Alaplap"};
        static const int   types[5] = {-1, DEVICE_TYPE_DRAM, DEVICE_TYPE_GPU, DEVICE_TYPE_STORAGE, DEVICE_TYPE_MOTHERBOARD};
        static bool off[5] = {false, false, false, false, false};
        QHBoxLayout* row = new QHBoxLayout();
        std::vector<QPushButton*> buttons;
        for(int i = 0; i < 5; i++)
        {
            QString label = (i == 2) ? QString::fromUtf8("Vide\xc3\xb3k\xc3\xa1rtya") : QString(names[i]);
            QPushButton* button = new QPushButton(label + " KI", ui->MainButtonsFrame);
            button->setProperty("label", label);
            row->addWidget(button);
            buttons.push_back(button);
        }
        ui->gridLayout_5->addLayout(row, 1, 0, 1, 6);

        for(int group = 0; group < 5; group++)
        {
        connect(buttons[group], &QPushButton::clicked, this, [group, buttons]()
        {
            bool turn_off = !off[group];
            for(RGBController* dev : ResourceManager::get()->GetRGBControllers())
            {
                if(dev->GetModeCount() == 0) continue;
                if(types[group] >= 0 && (int)dev->GetDeviceType() != types[group]) continue;
                std::string key = dev->GetName() + "|" + dev->GetLocation();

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
            for(int i = 0; i < 5; i++)
            {
                if(group == 0) off[i] = turn_off;
                buttons[i]->setText(buttons[i]->property("label").toString() + (off[i] ? " BE" : " KI"));
            }
        });
        }
    }
'''.replace('\n', nl)
s = s.replace(anchor, anchor + code)
s = '#include <map>' + nl + '#include <QPushButton>' + nl + '#include <QHBoxLayout>' + nl + s
io.open(p, 'w', encoding='utf-8', newline='').write(s)
print('patch ok')
