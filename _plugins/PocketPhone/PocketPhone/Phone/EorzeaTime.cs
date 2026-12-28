using System;

namespace PocketPhone.Phone;

public static class EorzeaTime
{
    // One Eorzean day (24 bells) lasts 70 real minutes: 3600 / 175 Eorzean seconds per real second.
    private const double Ratio = 3600.0 / 175.0;

    public static (int Bell, int Minute) Now()
    {
        var et = (long)(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() * Ratio / 1000.0);
        return ((int)(et / 3600 % 24), (int)(et / 60 % 60));
    }

    public static string Format(bool twentyFour)
    {
        var (h, m) = Now();
        if (twentyFour) return $"{h:00}:{m:00}";
        var h12 = h % 12 == 0 ? 12 : h % 12;
        return $"{h12}:{m:00} {(h < 12 ? "AM" : "PM")}";
    }
}
