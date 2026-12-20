/**
 * Christmastree configuration page (power, modes, appearance, schedule).
 */
angular
.module('Cleep')
.directive('christmastreeConfigComponent', ['$rootScope', 'cleepService', 'toastService', 'christmastreeService',
function($rootScope, cleepService, toastService, christmastreeService) {

    // Interval seconds — log-mapped from the % gauge (see _pctToSpeed).
    var MIN_SPEED = 0.05; // fastest (avoids soft-SPI "epilepsy" catch-up)
    var MAX_SPEED = 0.45; // slowest (still visibly moving)
    var DAY_LABELS = {
        mon: 'Monday',
        tue: 'Tuesday',
        wed: 'Wednesday',
        thu: 'Thursday',
        fri: 'Friday',
        sat: 'Saturday',
        sun: 'Sunday',
    };
    var COLOR_PRESETS = [
        { label: 'Warm white', value: '#ffd9a8' },
        { label: 'Cool white', value: '#ffffff' },
        { label: 'Red', value: '#ff0000' },
        { label: 'Green', value: '#00cc33' },
        { label: 'Gold', value: '#ffbf00' },
        { label: 'Blue', value: '#0080ff' },
        { label: 'Pink', value: '#ff66aa' },
        { label: 'Purple', value: '#9900ff' },
    ];

    var christmastreeConfigController = function() {
        var self = this;

        self.config = {};
        self.colorHex = '#ffffff';
        self.brightnessPct = 15;
        self.speedPct = 70; // ~0.12s default on the log curve
        self.modeOptions = [];
        self.selectedMode = 'solid';
        self.colorPresets = COLOR_PRESETS;
        self.selectedPreset = COLOR_PRESETS[0].value;
        self.restorePower = true;
        self.scheduleEnabled = false;
        self.timeOn = new Date(1970, 0, 1, 17, 0);
        self.timeOff = new Date(1970, 0, 1, 23, 0);
        self.dayOptions = Object.keys(DAY_LABELS).map(function(key) {
            return { label: DAY_LABELS[key], value: key };
        });
        self.selectedDays = Object.keys(DAY_LABELS);
        self.powerButtons = [
            {
                label: 'On',
                icon: 'lightbulb-on',
                color: 'md-primary',
                click: function() { self.turnOn(); },
            },
            {
                label: 'Off',
                icon: 'lightbulb-off',
                color: 'md-accent',
                click: function() { self.turnOff(); },
            },
        ];

        self.$onInit = function() {
            cleepService.getModuleConfig('christmastree');
        };

        $rootScope.$watch(function() {
            return cleepService.modules['christmastree']
                && cleepService.modules['christmastree'].config;
        }, function(newVal) {
            if (newVal && Object.keys(newVal).length) {
                Object.assign(self.config, newVal);
                if (Array.isArray(self.config.color) && self.config.color.length === 3) {
                    self.colorHex = self._rgbToHex(self.config.color);
                    self.selectedPreset = self._matchPreset(self.colorHex);
                }
                if (typeof self.config.brightness === 'number') {
                    var brightnessPct = Math.round(self.config.brightness * 100);
                    if (brightnessPct !== self.brightnessPct) {
                        self.brightnessPct = brightnessPct;
                    }
                }
                if (typeof self.config.speed === 'number') {
                    var speedPct = self._speedToPct(self.config.speed);
                    if (speedPct !== self.speedPct) {
                        self.speedPct = speedPct;
                    }
                }
                if (Array.isArray(self.config.modes)) {
                    self.modeOptions = self.config.modes;
                }
                if (self.config.mode) {
                    self.selectedMode = self.config.mode;
                }
                self.restorePower = self.config.restore_power !== false;
                self.scheduleEnabled = !!self.config.schedule_enabled;
                if (self.config.time_on) {
                    self.timeOn = self._dictToDate(self.config.time_on, 17, 0);
                }
                if (self.config.time_off) {
                    self.timeOff = self._dictToDate(self.config.time_off, 23, 0);
                }
                if (self.config.days) {
                    self.selectedDays = Object.keys(DAY_LABELS).filter(function(key) {
                        return !!self.config.days[key];
                    });
                }
            }
        });

        self.turnOn = function() {
            christmastreeService.on()
                .then(function(response) {
                    if (response.error) {
                        toastService.error(response.message || 'Unable to turn on');
                        return;
                    }
                    toastService.success('Tree on');
                })
                .finally(function() {
                    cleepService.reloadModuleConfig('christmastree');
                    cleepService.reloadDevices();
                });
        };

        self.turnOff = function() {
            christmastreeService.off()
                .then(function(response) {
                    if (response.error) {
                        toastService.error(response.message || 'Unable to turn off');
                        return;
                    }
                    toastService.success('Tree off');
                })
                .finally(function() {
                    cleepService.reloadModuleConfig('christmastree');
                    cleepService.reloadDevices();
                });
        };

        self.applyPreset = function(value) {
            var hex = value != null ? value : self.selectedPreset;
            if (!hex) {
                return;
            }
            self.colorHex = hex;
            self.applyColor();
        };

        self.applyColor = function() {
            var rgb = self._hexToRgb(self.colorHex);
            christmastreeService.setColor(rgb)
                .then(function(response) {
                    if (response.error) {
                        toastService.error(response.message || 'Unable to set colour');
                        return;
                    }
                    toastService.success('Colour applied');
                })
                .finally(function() {
                    cleepService.reloadModuleConfig('christmastree');
                    cleepService.reloadDevices();
                });
        };

        self.applyBrightness = function(value) {
            if (typeof value === 'number') {
                self.brightnessPct = value;
            }
            var brightness = Math.max(0, Math.min(100, Number(self.brightnessPct) || 0)) / 100;
            christmastreeService.setBrightness(brightness)
                .then(function(response) {
                    if (response.error) {
                        toastService.error(response.message || 'Unable to set brightness');
                        return;
                    }
                    self.config.brightness = brightness;
                });
        };

        self.applyMode = function(value) {
            var mode = value != null ? value : self.selectedMode;
            if (!mode) {
                return;
            }
            christmastreeService.setMode(mode)
                .then(function(response) {
                    if (response.error) {
                        toastService.error(response.message || 'Unable to set mode');
                        return;
                    }
                    toastService.success('Mode applied');
                })
                .finally(function() {
                    cleepService.reloadModuleConfig('christmastree');
                    cleepService.reloadDevices();
                });
        };

        self.applySpeed = function(value) {
            if (typeof value === 'number') {
                self.speedPct = value;
            }
            var speed = self._pctToSpeed(self.speedPct);
            christmastreeService.setSpeed(speed)
                .then(function(response) {
                    if (response.error) {
                        toastService.error(response.message || 'Unable to set speed');
                        return;
                    }
                    self.config.speed = speed;
                });
        };

        self.onRestorePower = function(value) {
            if (typeof value === 'boolean') {
                self.restorePower = value;
            }
            christmastreeService.setRestorePower(!!self.restorePower)
                .then(function(response) {
                    if (response.error) {
                        toastService.error(response.message || 'Unable to save restore option');
                        return;
                    }
                    toastService.success(self.restorePower ? 'Will restore power after restart' : 'Tree stays off after restart');
                })
                .finally(function() {
                    cleepService.reloadModuleConfig('christmastree');
                });
        };

        self.onScheduleEnabled = function(value) {
            if (typeof value === 'boolean') {
                self.scheduleEnabled = value;
            }
            self.applySchedule();
        };

        self.applySchedule = function() {
            var days = {};
            Object.keys(DAY_LABELS).forEach(function(key) {
                days[key] = self.selectedDays.indexOf(key) !== -1;
            });
            christmastreeService.setSchedule(
                !!self.scheduleEnabled,
                self._dateToDict(self.timeOn),
                self._dateToDict(self.timeOff),
                days
            )
                .then(function(response) {
                    if (response.error) {
                        toastService.error(response.message || 'Unable to save schedule');
                        return;
                    }
                    toastService.success('Schedule saved');
                })
                .finally(function() {
                    cleepService.reloadModuleConfig('christmastree');
                    cleepService.reloadDevices();
                });
        };

        self._matchPreset = function(hex) {
            var normalized = (hex || '').toLowerCase();
            for (var i = 0; i < COLOR_PRESETS.length; i++) {
                if (COLOR_PRESETS[i].value.toLowerCase() === normalized) {
                    return COLOR_PRESETS[i].value;
                }
            }
            return COLOR_PRESETS[0].value;
        };

        self._dateToDict = function(dateObj) {
            var d = dateObj instanceof Date ? dateObj : new Date(1970, 0, 1, 0, 0);
            return { hour: d.getHours(), minute: d.getMinutes() };
        };

        self._dictToDate = function(dict, defaultHour, defaultMinute) {
            var hour = dict && typeof dict.hour === 'number' ? dict.hour : defaultHour;
            var minute = dict && typeof dict.minute === 'number' ? dict.minute : defaultMinute;
            return new Date(1970, 0, 1, hour, minute);
        };

        // Logarithmic gauge: mid positions land in the useful band; ends are softer.
        self._pctToSpeed = function(pct) {
            var p = Math.max(0, Math.min(100, Number(pct) || 0)) / 100;
            return MAX_SPEED * Math.pow(MIN_SPEED / MAX_SPEED, p);
        };

        self._speedToPct = function(speed) {
            var s = Math.max(MIN_SPEED, Math.min(MAX_SPEED, Number(speed) || MAX_SPEED));
            var p = Math.log(s / MAX_SPEED) / Math.log(MIN_SPEED / MAX_SPEED);
            return Math.round(100 * Math.max(0, Math.min(1, p))) || 0;
        };

        self._hexToRgb = function(hex) {
            var value = (hex || '#ffffff').replace('#', '');
            if (value.length === 3) {
                value = value.split('').map(function(c) { return c + c; }).join('');
            }
            var num = parseInt(value, 16);
            return [
                ((num >> 16) & 255) / 255,
                ((num >> 8) & 255) / 255,
                (num & 255) / 255,
            ];
        };

        self._rgbToHex = function(rgb) {
            var toByte = function(v) {
                return Math.max(0, Math.min(255, Math.round(Number(v) * 255)));
            };
            var r = toByte(rgb[0]).toString(16).padStart(2, '0');
            var g = toByte(rgb[1]).toString(16).padStart(2, '0');
            var b = toByte(rgb[2]).toString(16).padStart(2, '0');
            return '#' + r + g + b;
        };
    };

    return {
        templateUrl: 'christmastree.config.html',
        replace: true,
        scope: true,
        controller: christmastreeConfigController,
        controllerAs: 'christmastreeCtl',
    };
}]);
