import io

HEADER = r'''/* LED BE/KI kapcsolok (sajat modositas) */
#pragma once

#include <map>
#include <string>
#include <vector>
#include <QAbstractButton>
#include <QFontMetrics>
#include <QPainter>
#include <QPalette>
#include "RGBController.h"

/* csuszo kapcsolo: zold = vilagit */
class LedToggle : public QAbstractButton
{
public:
    explicit LedToggle(QWidget* parent) : QAbstractButton(parent)
    {
        setCheckable(true);
        setCursor(Qt::PointingHandCursor);
        setMinimumHeight(32);
    }

    QSize sizeHint() const override
    {
        return QSize(46 + 10 + fontMetrics().horizontalAdvance(text()) + 8, 32);
    }

protected:
    void paintEvent(QPaintEvent*) override
    {
        QPainter p(this);
        p.setRenderHint(QPainter::Antialiasing);
        int top = (height() - 24) / 2;
        QColor track = isChecked() ? QColor(46, 184, 92) : QColor(120, 120, 120);
        if(!isEnabled()) track = QColor(90, 90, 90, 110);
        p.setPen(Qt::NoPen);
        p.setBrush(track);
        p.drawRoundedRect(QRectF(1, top, 46, 24), 12, 12);
        p.setBrush(isEnabled() ? QColor(255, 255, 255) : QColor(170, 170, 170));
        p.drawEllipse(QRectF(isChecked() ? 25 : 3, top + 2, 20, 20));
        p.setPen(palette().color(isEnabled() ? QPalette::Active : QPalette::Disabled, QPalette::WindowText));
        p.drawText(QRect(57, 0, width() - 57, height()), Qt::AlignVCenter | Qt::AlignLeft, text());
    }
};

namespace LedSwitch
{
    struct State
    {
        int                     mode;
        std::vector<RGBColor>   leds;
        std::vector<RGBColor>   mode_colors;
    };

    inline std::map<std::string, State>&                 Saved()     { static std::map<std::string, State> m; return m; }
    inline std::map<std::string, std::vector<RGBColor>>& ZoneSaved() { static std::map<std::string, std::vector<RGBColor>> m; return m; }
    inline std::map<std::string, int>&                   OldMode()   { static std::map<std::string, int> m; return m; }

    inline std::string Key(RGBController* dev) { return dev->GetName() + "|" + dev->GetLocation(); }

    inline int FindMode(RGBController* dev, const char* wanted)
    {
        for(unsigned int m = 0; m < dev->GetModeCount(); m++)
            if(dev->GetModeName(m) == wanted) return (int)m;
        return -1;
    }

    inline int PerLedMode(RGBController* dev)
    {
        for(const char* wanted : {"Static", "Direct"})
        {
            int m = FindMode(dev, wanted);
            if(m >= 0 && dev->GetModeColorMode(m) == MODE_COLORS_PER_LED) return m;
        }
        return -1;
    }

    /* alaplap es LED szalag vezerlo: a portok kulon kapcsolhatok */
    inline bool HasPorts(RGBController* dev)
    {
        int type = (int)dev->GetDeviceType();
        return (type == DEVICE_TYPE_MOTHERBOARD || type == DEVICE_TYPE_LEDSTRIP)
            && dev->GetZoneCount() > 0 && dev->GetModeCount() > 0 && PerLedMode(dev) >= 0;
    }

    inline bool ZoneDark(RGBController* dev, unsigned int z)
    {
        RGBColor* ptr = dev->GetZoneColorsPointer(z);
        unsigned int count = dev->GetZoneLEDsCount(z);
        if(!ptr) return true;
        for(unsigned int i = 0; i < count; i++)
            if(ptr[i] != 0) return false;
        return true;
    }

    /* vilagit-e most (zone = -1: az egesz eszkoz) */
    inline bool IsLit(RGBController* dev, int zone = -1)
    {
        if(dev->GetModeCount() == 0) return false;
        int mode = dev->GetActiveMode();
        unsigned int color_mode = dev->GetModeColorMode(mode);
        if(color_mode == MODE_COLORS_PER_LED)
        {
            if(zone >= 0) return !ZoneDark(dev, zone);
            RGBColor* ptr = dev->GetColorsPointer();
            if(ptr)
                for(unsigned int i = 0; i < dev->GetLEDCount(); i++)
                    if(ptr[i] != 0) return true;
            return false;
        }
        if(color_mode == MODE_COLORS_MODE_SPECIFIC)
        {
            for(unsigned int i = 0; i < dev->GetModeColorsCount(mode); i++)
                if(dev->GetModeColor(mode, i) != 0) return true;
            return false;
        }
        return dev->GetModeName(mode) != "Off";
    }

    inline void SetPorts(RGBController* dev, int zone, bool on)
    {
        std::string key = Key(dev);
        int active = dev->GetActiveMode();
        if(dev->GetModeColorMode(active) != MODE_COLORS_PER_LED)
        {
            bool was_on = IsLit(dev);
            if(was_on) OldMode()[key] = active;
            dev->SetActiveMode(PerLedMode(dev));
            for(unsigned int z = 0; z < dev->GetZoneCount(); z++)
                dev->SetAllZoneColors((int)z, was_on ? ToRGBColor(255, 255, 255) : 0);
        }
        for(unsigned int z = 0; z < dev->GetZoneCount(); z++)
        {
            if(zone >= 0 && (int)z != zone) continue;
            RGBColor* ptr = dev->GetZoneColorsPointer(z);
            unsigned int count = dev->GetZoneLEDsCount(z);
            if(!ptr || count == 0) continue;
            std::string zkey = key + "#" + std::to_string(z);
            if(!on)
            {
                if(!ZoneDark(dev, z)) ZoneSaved()[zkey].assign(ptr, ptr + count);
                dev->SetAllZoneColors((int)z, 0);
            }
            else if(ZoneDark(dev, z))
            {
                auto found = ZoneSaved().find(zkey);
                if(found != ZoneSaved().end())
                    for(unsigned int i = 0; i < count && i < found->second.size(); i++)
                        ptr[i] = found->second[i];
                else
                    dev->SetAllZoneColors((int)z, ToRGBColor(255, 255, 255));
            }
        }
        /* ha minden port vilagit, a regi effekt visszaall */
        bool all_lit = true;
        for(unsigned int z = 0; z < dev->GetZoneCount(); z++)
            if(dev->GetZoneLEDsCount(z) > 0 && ZoneDark(dev, z)) all_lit = false;
        if(on && all_lit && OldMode().count(key))
        {
            dev->SetActiveMode(OldMode()[key]);
            OldMode().erase(key);
        }
        dev->UpdateMode();
        dev->UpdateLEDs();
    }

    inline void SetDevice(RGBController* dev, bool on)
    {
        std::string key = Key(dev);
        if(!on)
        {
            if(IsLit(dev))
            {
                State st;
                st.mode = dev->GetActiveMode();
                RGBColor* ptr = dev->GetColorsPointer();
                if(ptr) st.leds.assign(ptr, ptr + dev->GetLEDCount());
                for(unsigned int i = 0; i < dev->GetModeColorsCount(st.mode); i++)
                    st.mode_colors.push_back(dev->GetModeColor(st.mode, i));
                Saved()[key] = st;
            }
            int target = -1;
            for(const char* wanted : {"Off", "Direct", "Static"})
                if(target < 0) target = FindMode(dev, wanted);
            if(target < 0) target = dev->GetActiveMode();
            dev->SetActiveMode(target);
            for(unsigned int i = 0; i < dev->GetModeColorsCount(target); i++)
                dev->SetModeColor(target, i, 0);
            dev->SetAllColors(0);
        }
        else
        {
            if(IsLit(dev)) return;
            auto it = Saved().find(key);
            if(it != Saved().end())
            {
                State& st = it->second;
                dev->SetActiveMode(st.mode);
                for(unsigned int i = 0; i < st.mode_colors.size() && i < dev->GetModeColorsCount(st.mode); i++)
                    dev->SetModeColor(st.mode, i, st.mode_colors[i]);
                RGBColor* ptr = dev->GetColorsPointer();
                if(ptr)
                    for(unsigned int i = 0; i < st.leds.size() && i < dev->GetLEDCount(); i++)
                        ptr[i] = st.leds[i];
            }
            else
            {
                int target = -1;
                for(const char* wanted : {"Static", "Direct"})
                    if(target < 0) target = FindMode(dev, wanted);
                if(target < 0) target = dev->GetActiveMode();
                dev->SetActiveMode(target);
                for(unsigned int i = 0; i < dev->GetModeColorsCount(target); i++)
                    dev->SetModeColor(target, i, ToRGBColor(255, 255, 255));
                dev->SetAllColors(ToRGBColor(255, 255, 255));
            }
            int mode = dev->GetActiveMode();
            if(dev->GetModeFlags(mode) & MODE_FLAG_HAS_BRIGHTNESS)
                dev->SetModeBrightness(mode, dev->GetModeBrightnessMax(mode));
        }
        dev->UpdateMode();
        dev->UpdateLEDs();
    }

    inline void Set(RGBController* dev, int zone, bool on)
    {
        if(dev->GetModeCount() == 0) return;
        if(HasPorts(dev)) SetPorts(dev, zone, on);
        else              SetDevice(dev, on);
    }
}
'''

# 1) kapcsolo a sajat oldalon minden eszkozhoz
PAGE = r'''
    /* LED BE/KI gombok az eszkoz oldalan */
    if(device->GetModeCount() > 0)
    {
        QGridLayout* bar = new QGridLayout();
        std::vector<std::pair<int, LedToggle*>> list;
        std::vector<int> zones = {-1};
        if(LedSwitch::HasPorts(device) && device->GetZoneCount() > 1)
            for(unsigned int z = 0; z < device->GetZoneCount(); z++) zones.push_back((int)z);
        for(unsigned int i = 0; i < zones.size(); i++)
        {
            int zone = zones[i];
            LedToggle* button = new LedToggle(this);
            bar->addWidget(button, i / 4, i % 4);
            list.push_back({zone, button});
        }
        ui->OpenRGBDevicePageUiGridLayout->addLayout(bar, 2, 0, 1, 2);

        RGBController* dev = device;
        auto refresh = [dev, list]()
        {
            for(const auto& item : list)
            {
                int zone = item.first;
                QString name = zone < 0 ? QString::fromUtf8("LED vil\xc3\xa1g\xc3\xadt\xc3\xa1s") : QString::fromStdString(dev->GetZoneName(zone));
                bool usable = zone < 0 || dev->GetZoneLEDsCount(zone) > 0;
                item.second->setEnabled(usable);
                item.second->setToolTip(usable ? QString() : QString::fromUtf8("El\xc5\x91" "bb add meg a LED-ek sz\xc3\xa1m\xc3\xa1t (Eszk\xc3\xb6z szerkeszt\xc3\xa9se)"));
                item.second->setText(name);
                item.second->setChecked(usable && LedSwitch::IsLit(dev, zone));
            }
        };
        for(const auto& item : list)
        {
            int zone = item.first;
            connect(item.second, &QAbstractButton::clicked, this, [dev, zone, refresh]()
            {
                LedSwitch::Set(dev, zone, !LedSwitch::IsLit(dev, zone));
                refresh();
            });
        }
        QTimer* timer = new QTimer(this);
        connect(timer, &QTimer::timeout, this, refresh);
        timer->start(500);
        refresh();
    }
'''

def patch(path, code, includes):
    s = io.open(path, encoding='utf-8', newline='').read()
    nl = '\r\n' if '\r\n' in s else '\n'
    anchor = 'ui->setupUi(this);'
    assert s.count(anchor) == 1, path
    if code is PAGE:
        # a gombok a konstruktor vegen keszulnek, amikor az oldal mar fel van toltve
        start = s.index(anchor)
        end = s.index(nl + '}' + nl, start)
        s = s[:end] + nl + code.replace('\n', nl) + s[end:]
    else:
        s = s.replace(anchor, anchor + code.replace('\n', nl))
    s = ''.join('#include ' + i + nl for i in includes) + s
    io.open(path, 'w', encoding='utf-8', newline='').write(s)

# 2) jobb klikk az eszkozlistan: eltavolitas a listabol
MENU = r'''
    /* jobb klikk az eszkoz fuleken: eltavolitas a listabol */
    ui->DevicesTabBar->tabBar()->setContextMenuPolicy(Qt::CustomContextMenu);
    connect(ui->DevicesTabBar->tabBar(), &QWidget::customContextMenuRequested, this, [this](const QPoint& pos)
    {
        QTabBar* bar = ui->DevicesTabBar->tabBar();
        int idx = bar->tabAt(pos);
        if(idx < 0) return;
        OpenRGBDevicePage* page = dynamic_cast<OpenRGBDevicePage*>(ui->DevicesTabBar->widget(idx));
        if(page == nullptr) return;
        RGBController* dev = page->GetController();
        QMenu menu(this);
        QAction* remove = menu.addAction(QString::fromUtf8("Elt\xc3\xa1vol\xc3\xadt\xc3\xa1s a list\xc3\xa1" "b\xc3\xb3l"));
        if(menu.exec(bar->mapToGlobal(pos)) == remove)
            QTimer::singleShot(0, this, [dev]() { DetectionManager::get()->UnregisterRGBController(dev); });
    });
'''

io.open('qt/LedSwitch.h', 'w', encoding='utf-8', newline='\n').write(HEADER)
inc = ['<QGridLayout>', '<QPushButton>', '<QTimer>', '<vector>', '"../LedSwitch.h"']
patch('qt/OpenRGBDevicePage/OpenRGBDevicePage.cpp', PAGE, inc)
patch('qt/OpenRGBDialog/OpenRGBDialog.cpp', MENU, ['<QMenu>', '<QTimer>', '"DetectionManager.h"', '"OpenRGBDevicePage.h"'])
print('patch ok')
