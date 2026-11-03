
#include "CvGameCoreDLL.h"
#include "Profile.h"

static __declspec(naked)unsigned __int64 __cdecl RDTSC(void)
{
	__asm
	{
		rdtsc
		ret; // return value at EDX : EAX
	}
}

Profiler::Profiler(const char* szName)
	: m_szName(szName)
	, m_iStartTime(RDTSC())
	, m_bStopped(false)
{
}

Profiler::~Profiler()
{
	stop();
}

void Profiler::stop()
{
	if (m_bStopped)
	{
		return;
	}
	m_bStopped = true;
	unsigned __int64 iTime = RDTSC();
	iTime -= m_iStartTime;
	GC.getProfiler().addSample(iTime, m_szName);
}

ProfilerManager::ProfilerManager()
	: m_iCalibrationClocks(0)
{
	m_iCalibrationCounter.QuadPart = 0;
}

void ProfilerManager::addSample(unsigned __int64 iTime, const char* szName)
{
	// The storage is not thread safe. Samples from TBB worker threads are dropped,
	// so only measuring points on the main thread show up in the output.
	if (!GC.isMainThread())
	{
		return;
	}

	if (m_iCalibrationClocks == 0)
	{
		m_iCalibrationClocks = RDTSC();
		QueryPerformanceCounter(&m_iCalibrationCounter);
	}

	SampleStorageTypes::iterator pIterator = m_Samples.find(szName);
	if (pIterator == m_Samples.end())
	{
		Sample kSample;
		kSample.iCount = 1;
		kSample.iTotal = iTime;
		kSample.iMax = iTime;
		m_Samples.insert(std::make_pair(szName, kSample));
	}
	else
	{
		Sample& kSample = pIterator->second;
		kSample.iCount++;
		kSample.iTotal += iTime;
		if (iTime > kSample.iMax)
		{
			kSample.iMax = iTime;
		}
	}
}

const char* ProfilerManager::playerBucket(const CvPlayer& kPlayer, const char* szHuman, const char* szColonial, const char* szNative, const char* szKing, const char* szOther)
{
	if (kPlayer.isHuman())
	{
		return szHuman;
	}
	switch (kPlayer.getCivCategoryTypes())
	{
	case CIV_CATEGORY_COLONIAL:
		return szColonial;
	case CIV_CATEGORY_NATIVE:
		return szNative;
	case CIV_CATEGORY_KING:
		return szKing;
	default:
		return szOther;
	}
}

void ProfilerManager::writeFile() const
{
	if (m_Samples.empty())
	{
		return;
	}

	// RDTSC clocks per millisecond, measured against the Windows performance counter
	// over the whole session (modern CPUs have a constant-rate TSC).
	double fClocksPerMs = 0.0;
	LARGE_INTEGER iCounterNow;
	LARGE_INTEGER iFrequency;
	if (QueryPerformanceCounter(&iCounterNow) && QueryPerformanceFrequency(&iFrequency) && iFrequency.QuadPart > 0)
	{
		const double fElapsedMs = (double)(iCounterNow.QuadPart - m_iCalibrationCounter.QuadPart) * 1000.0 / (double)iFrequency.QuadPart;
		if (fElapsedMs > 0.0)
		{
			fClocksPerMs = (double)(__int64)(RDTSC() - m_iCalibrationClocks) / fElapsedMs;
		}
	}

	CvString filename = gDLL->getModName();
	filename.append("Profile output.txt");

	// Using C style file writing
	// The reason is that C++ style apparently has a known bug in our compiler and it won't compile in some projects (like ours).
	// The precise cause is unknown, but the recommendation is to use C style file writing.
	FILE *f = fopen(filename.GetCString(), "w");
	if (f != NULL)
	{
		// No game access here: this also runs from CvGlobals::uninit() when the game object may be gone.
		fprintf(f, "CPU clocks per ms: %.0f. Times are cumulative since the game was started; the CvGame::doTurn call count is the number of turns played.\n", fClocksPerMs);
		fprintf(f, "Name\tNumber of calls\tTotal ms\tAverage ms\tMax ms\tTotal clocks\n");

		// largest total time first
		std::vector< std::pair<unsigned __int64, const char*> > aOrder;
		for (SampleStorageTypes::const_iterator iterator = m_Samples.begin(); iterator != m_Samples.end(); ++iterator)
		{
			aOrder.push_back(std::make_pair(iterator->second.iTotal, iterator->first));
		}
		std::sort(aOrder.begin(), aOrder.end());
		std::reverse(aOrder.begin(), aOrder.end());

		for (unsigned int i = 0; i < aOrder.size(); ++i)
		{
			const Sample& kSample = m_Samples.find(aOrder[i].second)->second;
			const double fTotal = fClocksPerMs > 0.0 ? (double)(__int64)kSample.iTotal / fClocksPerMs : 0.0;
			const double fMax = fClocksPerMs > 0.0 ? (double)(__int64)kSample.iMax / fClocksPerMs : 0.0;

			fprintf(f, "%s", aOrder[i].second);
			fprintf(f, "\t%I64u", kSample.iCount);
			fprintf(f, "\t%.1f", fTotal);
			fprintf(f, "\t%.3f", fTotal / (double)(__int64)kSample.iCount);
			fprintf(f, "\t%.1f", fMax);
			fprintf(f, "\t%I64u", kSample.iTotal);
			fprintf(f, "\n");
		}
		fclose(f);
	}
}
