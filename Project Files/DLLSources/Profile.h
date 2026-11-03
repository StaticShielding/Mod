#ifndef PROFILE_H
#define PROFILE_H

#ifdef PROFILING_ENABLED
#define MOD_PROFILE( x ) Profiler profileSession( x );
// Splits one measuring point into one bucket per player type. x must be a string literal.
#define MOD_PROFILE_PLAYER( x, kPlayer ) Profiler profileSession( ProfilerManager::playerBucket(kPlayer, x " [human]", x " [colonial AI]", x " [native]", x " [king]", x " [other]") );
// Rewrites the output file. Called once per game turn, so data survives a crash or a forced exit.
#define MOD_PROFILE_WRITE_FILE() GC.getProfiler().writeFile();
// Measures a section that does not match a block: from BEGIN to END or to the end of the scope,
// whichever comes first. var names the timer, so several sections can share one scope.
#define MOD_PROFILE_SECTION_BEGIN( var, x ) Profiler var( x );
#define MOD_PROFILE_PLAYER_SECTION_BEGIN( var, x, kPlayer ) Profiler var( ProfilerManager::playerBucket(kPlayer, x " [human]", x " [colonial AI]", x " [native]", x " [king]", x " [other]") );
#define MOD_PROFILE_SECTION_END( var ) var.stop();
#else
#define MOD_PROFILE( x )
#define MOD_PROFILE_PLAYER( x, kPlayer )
#define MOD_PROFILE_WRITE_FILE()
#define MOD_PROFILE_SECTION_BEGIN( var, x )
#define MOD_PROFILE_PLAYER_SECTION_BEGIN( var, x, kPlayer )
#define MOD_PROFILE_SECTION_END( var )
#endif

class CvPlayer;

class Profiler
{
public:
	explicit Profiler(const char* szName);
	~Profiler();

	// records the sample now; the destructor then records nothing
	void stop();

private:
	const char* m_szName;
	unsigned __int64 m_iStartTime;
	bool m_bStopped;
};

class ProfilerManager
{
public:
	ProfilerManager();

	void addSample(unsigned __int64 iTime, const char* szName);

	void writeFile() const;

	static const char* playerBucket(const CvPlayer& kPlayer, const char* szHuman, const char* szColonial, const char* szNative, const char* szKing, const char* szOther);

private:
	struct Sample
	{
		unsigned __int64 iCount;
		unsigned __int64 iTotal;
		unsigned __int64 iMax;
	};
	// Keyed by the address of the name literal: no string allocation per sample.
	typedef std::map<const char*, Sample> SampleStorageTypes;

	SampleStorageTypes m_Samples;

	// clock calibration: converts RDTSC clocks to milliseconds when writing the file
	unsigned __int64 m_iCalibrationClocks;
	LARGE_INTEGER m_iCalibrationCounter;
};

#endif
