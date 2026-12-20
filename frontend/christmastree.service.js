/**
 * Christmastree Angular service — RPC helpers for the RGB Xmas Tree HAT.
 */
angular
.module('Cleep')
.service('christmastreeService', ['rpcService',
function(rpcService) {
    var self = this;

    self.on = function() {
        return rpcService.sendCommand('on', 'christmastree');
    };

    self.off = function() {
        return rpcService.sendCommand('off', 'christmastree');
    };

    self.setColor = function(color) {
        return rpcService.sendCommand('set_color', 'christmastree', {
            color: color,
        });
    };

    self.setBrightness = function(brightness) {
        return rpcService.sendCommand('set_brightness', 'christmastree', {
            brightness: brightness,
        });
    };

    self.setMode = function(mode) {
        return rpcService.sendCommand('set_mode', 'christmastree', {
            mode: mode,
        });
    };

    self.setSpeed = function(speed) {
        return rpcService.sendCommand('set_speed', 'christmastree', {
            speed: speed,
        });
    };

    self.setRestorePower = function(enabled) {
        return rpcService.sendCommand('set_restore_power', 'christmastree', {
            enabled: enabled,
        });
    };

    self.setSchedule = function(enabled, timeOn, timeOff, days) {
        return rpcService.sendCommand('set_schedule', 'christmastree', {
            enabled: enabled,
            time_on: timeOn,
            time_off: timeOff,
            days: days,
        });
    };
}]);
